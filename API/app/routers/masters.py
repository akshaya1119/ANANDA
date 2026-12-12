from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy import asc, cast, String
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_user
from app.services.master_service import (
    MASTER_SPECS,
    MasterSpec,
    build_record_kwargs,
    export_records_bytes,
    get_master_spec,
    import_parsed_rows,
    parse_cell_value,
    parse_tabular_input,
    query_master_records,
    _sync_postgres_sequence,
)

router = APIRouter(prefix="/api/masters", tags=["Masters"])

RESERVED_QUERY_PARAMS = {"page", "pagesize", "search", "sortby", "sortorder"}


def _require_spec(master_key: str) -> MasterSpec:
    spec = get_master_spec(master_key)
    if spec is None:
        raise ValueError(f"Unknown master '{master_key}'.")
    return spec


def _parse_pk_value(spec: MasterSpec, record_id: str) -> Any:
    pk_spec = spec.field_by_name()[spec.pk_field]
    val, err = parse_cell_value(record_id, pk_spec)
    if err or val is None:
        raise ValueError(err or f"Invalid {spec.pk_field}")
    return val


@router.get("/meta")
def get_masters_meta(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    masters_list = []
    for spec in MASTER_SPECS.values():
        count = db.query(spec.model).count()
        masters_list.append(
            {
                "key": spec.key,
                "title": spec.title,
                "description": spec.description,
                "tableName": spec.table_name,
                "pkField": spec.pk_field,
                "pkAuto": spec.pk_auto,
                "totalCount": count,
                "fields": [
                    {
                        "name": f.name,
                        "label": f.label,
                        "type": f.ftype,
                        "required": f.required,
                        "searchable": f.searchable,
                        "filterable": f.filterable,
                        "summary": f.summary,
                    }
                    for f in spec.fields
                ],
                "sampleRow": spec.sample_rows[0] if spec.sample_rows else None,
            }
        )
    return {"Masters": masters_list}


@router.get("/{master_key}/filters")
def get_master_filter_options(
    master_key: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    options: Dict[str, list] = {}
    for fspec in spec.fields:
        if not fspec.filterable:
            continue
        col = getattr(spec.model, fspec.attr)
        rows = (
            db.query(col)
            .filter(col.isnot(None), cast(col, String) != "")
            .distinct()
            .order_by(asc(col))
            .limit(100)
            .all()
        )
        options[fspec.name] = [str(r[0]) for r in rows if r[0] is not None]
    return {"Filters": options}


@router.get("/{master_key}/template")
def download_master_template(
    master_key: str,
    format: str = Query(default="csv"),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    rows = [dict(r) for r in spec.sample_rows]
    content, media_type, filename = export_records_bytes(spec, rows, fmt=format)
    ext = "xlsx" if format.lower() == "xlsx" else "csv"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{spec.key}_template.{ext}"'},
    )


@router.get("/{master_key}/export")
def export_master_data(
    master_key: str,
    request: Request,
    format: str = Query(default="csv"),
    search: str = Query(default=""),
    sortBy: Optional[str] = Query(default=None),
    sortOrder: str = Query(default="desc"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    filters = {
        k: v
        for k, v in request.query_params.items()
        if k.lower() not in RESERVED_QUERY_PARAMS and k.lower() != "format"
    }
    res = query_master_records(
        db,
        spec,
        page=1,
        page_size=50000,
        search=search,
        sort_by=sortBy,
        sort_order=sortOrder,
        filters=filters,
    )
    content, media_type, filename = export_records_bytes(spec, res["Items"], fmt=format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{master_key}/import/preview")
async def preview_master_import(
    master_key: str,
    file: Optional[UploadFile] = File(default=None),
    raw_text: Optional[str] = Form(default=None),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    try:
        file_bytes = await file.read() if file is not None else None
        filename = file.filename if file is not None else None
        if not file_bytes and not (raw_text and raw_text.strip()):
            return JSONResponse(
                status_code=400,
                content={"Message": "Please upload a CSV/TSV/Excel file or paste tabular data."},
            )

        parsed = parse_tabular_input(
            spec,
            file_bytes=file_bytes,
            filename=filename,
            raw_text=raw_text,
        )
        # Format datetime objects cleanly for JSON preview
        preview_rows = []
        for row in parsed["rows"][:25]:
            formatted = {}
            for k, v in row.items():
                formatted[k] = v.isoformat() if hasattr(v, "isoformat") else v
            preview_rows.append(formatted)

        return {
            "format": parsed["format"],
            "headers": parsed["headers"],
            "matchedColumns": parsed["matchedColumns"],
            "unmappedColumns": parsed["unmappedColumns"],
            "totalRows": parsed["totalRows"],
            "previewRows": preview_rows,
            "errorCount": len(parsed["rowErrors"]),
            "rowErrors": parsed["rowErrors"][:50],
        }
    except ValueError as ve:
        return JSONResponse(status_code=400, content={"Message": str(ve)})
    except Exception as ex:
        return JSONResponse(status_code=500, content={"Message": f"Preview failed: {ex}"})


@router.post("/{master_key}/import")
async def import_master_data(
    master_key: str,
    file: Optional[UploadFile] = File(default=None),
    raw_text: Optional[str] = Form(default=None),
    mode: str = Form(default="upsert"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    safe_mode = mode if mode in ("upsert", "insert_skip") else "upsert"
    try:
        file_bytes = await file.read() if file is not None else None
        filename = file.filename if file is not None else None
        if not file_bytes and not (raw_text and raw_text.strip()):
            return JSONResponse(
                status_code=400,
                content={"Message": "Please upload a CSV/TSV/Excel file or paste tabular data."},
            )

        parsed = parse_tabular_input(
            spec,
            file_bytes=file_bytes,
            filename=filename,
            raw_text=raw_text,
        )
        result = import_parsed_rows(db, spec, parsed, mode=safe_mode)
        return result
    except ValueError as ve:
        db.rollback()
        return JSONResponse(status_code=400, content={"Message": str(ve)})
    except Exception as ex:
        db.rollback()
        return JSONResponse(status_code=500, content={"Message": f"Import failed: {ex}"})


@router.get("/{master_key}")
def list_master_records(
    master_key: str,
    request: Request,
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=500),
    search: str = Query(default=""),
    sortBy: Optional[str] = Query(default=None),
    sortOrder: str = Query(default="desc"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    filters = {
        k: v
        for k, v in request.query_params.items()
        if k.lower() not in RESERVED_QUERY_PARAMS
    }
    return query_master_records(
        db,
        spec,
        page=page,
        page_size=pageSize,
        search=search,
        sort_by=sortBy,
        sort_order=sortOrder,
        filters=filters,
    )


@router.post("/{master_key}", status_code=status.HTTP_201_CREATED)
def create_master_record(
    master_key: str,
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    kwargs, errors = build_record_kwargs(spec, payload, partial=False)
    if errors:
        return JSONResponse(status_code=400, content={"Message": "; ".join(errors)})

    if spec.pk_attr in kwargs and kwargs[spec.pk_attr] is not None:
        pk_col = getattr(spec.model, spec.pk_attr)
        exists = db.query(spec.model).filter(pk_col == kwargs[spec.pk_attr]).first()
        if exists is not None:
            return JSONResponse(
                status_code=409,
                content={"Message": f"Record with {spec.pk_field}='{kwargs[spec.pk_attr]}' already exists."},
            )

    try:
        record = spec.model(**kwargs)
        db.add(record)
        db.flush()
        _sync_postgres_sequence(db, spec)
        db.commit()
        db.refresh(record)
        return record.to_dict()
    except Exception as ex:
        db.rollback()
        return JSONResponse(status_code=500, content={"Message": f"Failed to create record: {ex}"})


@router.put("/{master_key}/{record_id}")
def update_master_record(
    master_key: str,
    record_id: str,
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    try:
        pk_val = _parse_pk_value(spec, record_id)
    except ValueError as ve:
        return JSONResponse(status_code=400, content={"Message": str(ve)})

    pk_col = getattr(spec.model, spec.pk_attr)
    record = db.query(spec.model).filter(pk_col == pk_val).first()
    if record is None:
        return JSONResponse(status_code=404, content={"Message": "Record not found."})

    kwargs, errors = build_record_kwargs(spec, payload, partial=True)
    if errors:
        return JSONResponse(status_code=400, content={"Message": "; ".join(errors)})

    try:
        for attr, val in kwargs.items():
            if attr != spec.pk_attr:
                setattr(record, attr, val)
        db.commit()
        db.refresh(record)
        return record.to_dict()
    except Exception as ex:
        db.rollback()
        return JSONResponse(status_code=500, content={"Message": f"Failed to update record: {ex}"})


@router.delete("/{master_key}/{record_id}")
def delete_master_record(
    master_key: str,
    record_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    spec = get_master_spec(master_key)
    if spec is None:
        return JSONResponse(status_code=404, content={"Message": f"Master '{master_key}' not found."})

    try:
        pk_val = _parse_pk_value(spec, record_id)
    except ValueError as ve:
        return JSONResponse(status_code=400, content={"Message": str(ve)})

    pk_col = getattr(spec.model, spec.pk_attr)
    record = db.query(spec.model).filter(pk_col == pk_val).first()
    if record is None:
        return JSONResponse(status_code=404, content={"Message": "Record not found."})

    try:
        db.delete(record)
        db.commit()
        return {"Message": "Record deleted successfully."}
    except Exception as ex:
        db.rollback()
        return JSONResponse(status_code=500, content={"Message": f"Failed to delete record: {ex}"})
