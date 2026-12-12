import { useState, useMemo } from 'react';
import { Printer, X, FileText, LayoutGrid, Tag } from 'lucide-react';
import { encodeCode128B } from '@/utils/code128';

function BarcodeSvg({ value, height = 38, moduleWidth = 1.4, vertical = false }) {
  const { bars, totalWidth } = useMemo(() => encodeCode128B(value), [value]);
  const svgWidth = totalWidth * moduleWidth;

  if (vertical) {
    return (
      <div className="inline-flex flex-col items-center">
        <svg
          width={height}
          height={svgWidth}
          viewBox={`0 0 ${height} ${svgWidth}`}
          shapeRendering="crispEdges"
        >
          <g transform={`translate(0, ${svgWidth}) rotate(-90)`}>
            {bars.map((b, i) => (
              <rect
                key={i}
                x={b.x * moduleWidth}
                y={0}
                width={b.width * moduleWidth}
                height={height}
                fill="#000000"
              />
            ))}
          </g>
        </svg>
      </div>
    );
  }

  return (
    <svg
      width={svgWidth}
      height={height}
      viewBox={`0 0 ${svgWidth} ${height}`}
      shapeRendering="crispEdges"
    >
      {bars.map((b, i) => (
        <rect
          key={i}
          x={b.x * moduleWidth}
          y={0}
          width={b.width * moduleWidth}
          height={height}
          fill="#000000"
        />
      ))}
    </svg>
  );
}

export default function AwardSheetPrintModal({ data, onClose }) {
  const sheets = data?.Sheets || [];
  const defaultLayout =
    (data?.CodingType || '').toLowerCase().includes('packet') ? 'packet' : 'overlay';

  const [layoutMode, setLayoutMode] = useState(defaultLayout); // 'overlay' | 'full' | 'packet'
  const [univCode, setUnivCode] = useState('VKSU');
  const [evalCenterLabel, setEvalCenterLabel] = useState('VKSU-Evaluation Center');
  const [offsetX, setOffsetX] = useState(0);
  const [offsetY, setOffsetY] = useState(0);

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/75 backdrop-blur-xs flex flex-col">
      {/* Print CSS: hides modal chrome and prints only .omr-print-container */}
      <style>{`
        @media print {
          body * {
            visibility: hidden !important;
          }
          .omr-print-container,
          .omr-print-container * {
            visibility: visible !important;
          }
          .omr-print-container {
            position: absolute !important;
            left: 0 !important;
            top: 0 !important;
            width: 100% !important;
            margin: 0 !important;
            padding: 0 !important;
            background: #ffffff !important;
          }
          .omr-sheet-page {
            box-shadow: none !important;
            border: none !important;
            margin: 0 !important;
            page-break-after: always !important;
            break-after: page !important;
          }
          .omr-sheet-page:last-child {
            page-break-after: auto !important;
            break-after: auto !important;
          }
          @page {
            size: A4 portrait;
            margin: 0;
          }
        }
      `}</style>

      {/* Non-Printable Toolbar */}
      <div className="bg-white border-b border-slate-200 px-6 py-3 flex flex-wrap items-center justify-between gap-3 shrink-0 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
            <Printer size={18} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Print OMR Award Sheet ({data?.OMRFrom} → {data?.OMRTo})
            </h3>
            <p className="text-xs text-slate-500">
              {data?.TotalSheets} sheet(s) &bull; {data?.TotalCodes} copy code(s)
            </p>
          </div>
        </div>

        {/* Layout Selector */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg bg-slate-100 p-1 border border-slate-200">
            <button
              type="button"
              onClick={() => setLayoutMode('overlay')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                layoutMode === 'overlay'
                  ? 'bg-white text-indigo-700 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <FileText size={13} /> Pre-Printed OMR Overlay
            </button>
            <button
              type="button"
              onClick={() => setLayoutMode('full')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                layoutMode === 'full'
                  ? 'bg-white text-indigo-700 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <LayoutGrid size={13} /> Full Plain-Paper Sheet
            </button>
            <button
              type="button"
              onClick={() => setLayoutMode('packet')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                layoutMode === 'packet'
                  ? 'bg-white text-indigo-700 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Tag size={13} /> Packet Labels
            </button>
          </div>
        </div>

        {/* Print Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={univCode}
            onChange={(e) => setUnivCode(e.target.value)}
            title="Counterfoil Centre Short Code"
            className="w-20 px-2 py-1.5 text-xs rounded border border-slate-300"
            placeholder="VKSU"
          />
          <input
            type="text"
            value={evalCenterLabel}
            onChange={(e) => setEvalCenterLabel(e.target.value)}
            title="Foil Evaluation Center Name"
            className="w-44 px-2 py-1.5 text-xs rounded border border-slate-300"
            placeholder="VKSU-Evaluation Center"
          />
          {layoutMode === 'overlay' && (
            <div className="flex items-center gap-1.5 text-[11px] text-slate-600 bg-slate-100 px-2.5 py-1 rounded border border-slate-200">
              <span>X(mm):</span>
              <input
                type="number"
                step="0.5"
                value={offsetX}
                onChange={(e) => setOffsetX(Number(e.target.value))}
                className="w-12 px-1 py-0.5 border border-slate-300 rounded bg-white text-center"
              />
              <span>Y(mm):</span>
              <input
                type="number"
                step="0.5"
                value={offsetY}
                onChange={(e) => setOffsetY(Number(e.target.value))}
                className="w-12 px-1 py-0.5 border border-slate-300 rounded bg-white text-center"
              />
            </div>
          )}

          <button
            type="button"
            onClick={handlePrint}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold shadow-sm cursor-pointer"
          >
            <Printer size={14} /> Print OMR
          </button>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-100 cursor-pointer"
          >
            <X size={16} />
          </button>
        </div>
      </div>

      {/* Scrollable Sheet Preview */}
      <div className="flex-1 overflow-y-auto p-6 bg-slate-800/80">
        <div className="omr-print-container flex flex-col items-center gap-6">
          {layoutMode === 'packet' ? (
            <div className="omr-sheet-page bg-white w-[210mm] min-h-[297mm] p-[12mm] shadow-2xl text-slate-900">
              <div className="grid grid-cols-2 gap-4">
                {sheets.map((sheet) => {
                  const firstCode = sheet.CODES[0]?.BCODE || '';
                  const lastCode = sheet.CODES[sheet.CODES.length - 1]?.BCODE || '';
                  return (
                    <div
                      key={sheet.OMR_NO}
                      className="border-2 border-slate-800 rounded-lg p-4 space-y-2 break-inside-avoid"
                    >
                      <div className="flex items-center justify-between border-b border-slate-300 pb-1.5">
                        <span className="text-xs font-bold uppercase tracking-wider">
                          {evalCenterLabel}
                        </span>
                        <span className="text-xs font-mono font-bold">
                          Session: {sheet.ADM_SESSION}
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <div>
                          <div className="text-lg font-mono font-extrabold">
                            OMR: {sheet.OMR_NO}
                          </div>
                          <div className="text-xs font-semibold text-slate-700">
                            Paper: {sheet.PAPER_CODE} ({sheet.SUB_TYPE})
                          </div>
                        </div>
                        <BarcodeSvg value={sheet.OMR_NO} height={36} moduleWidth={1.3} />
                      </div>
                      <div className="text-[11px] text-slate-700 truncate">
                        {sheet.PAPER_DISPLAY}
                      </div>
                      <div className="pt-1 border-t border-slate-200 flex items-center justify-between text-xs font-mono">
                        <span>
                          Range: <strong>{firstCode}</strong> → <strong>{lastCode}</strong>
                        </span>
                        <span className="font-bold">Copies: {sheet.COUNT}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            sheets.map((sheet) => {
              const rows25 = Array.from({ length: 25 }, (_, i) => sheet.CODES[i] || null);
              if (layoutMode === 'overlay') {
                return (
                  <div
                    key={sheet.OMR_NO}
                    className="omr-sheet-page relative bg-white w-[210mm] h-[297mm] shadow-2xl overflow-hidden text-black"
                    style={{ fontFamily: "'Courier New', Courier, monospace" }}
                  >
                    <div
                      className="absolute inset-0"
                      style={{ transform: `translate(${offsetX}mm, ${offsetY}mm)` }}
                    >
                      {/* Session Top Center */}
                      <div
                        className="absolute text-[12px] font-bold tracking-wide"
                        style={{ top: '12mm', left: '84mm' }}
                      >
                        Session : {sheet.ADM_SESSION}
                      </div>

                      {/* Counter Foil Left Stub Metadata */}
                      <div
                        className="absolute text-[12px] font-bold"
                        style={{ top: '39mm', left: '22mm' }}
                      >
                        {sheet.OMR_NO}
                      </div>
                      <div
                        className="absolute text-[12px]"
                        style={{ top: '46.5mm', left: '22mm' }}
                      >
                        {sheet.SUB_TYPE}
                      </div>
                      <div
                        className="absolute text-[12px]"
                        style={{ top: '53.5mm', left: '22mm' }}
                      >
                        {univCode}
                      </div>
                      <div
                        className="absolute text-[12px]"
                        style={{ top: '71mm', left: '22mm' }}
                      >
                        {sheet.PAPER_CODE}
                      </div>
                      <div
                        className="absolute text-[12px]"
                        style={{ top: '79mm', left: '22mm' }}
                      >
                        {sheet.MM}
                      </div>

                      {/* Vertical OMR Barcode */}
                      <div
                        className="absolute flex items-center gap-1"
                        style={{ top: '26mm', left: '53mm' }}
                      >
                        <div className="text-[9px] font-mono writing-mode-vertical rotate-180 select-none" style={{ writingMode: 'vertical-rl' }}>
                          {sheet.OMR_NO}
                        </div>
                        <BarcodeSvg
                          value={sheet.OMR_NO}
                          height={44}
                          moduleWidth={1.15}
                          vertical
                        />
                      </div>

                      {/* Foil Right Side Metadata */}
                      <div
                        className="absolute text-[14px] font-bold"
                        style={{ top: '39mm', left: '100mm' }}
                      >
                        {sheet.OMR_NO}
                      </div>
                      <div
                        className="absolute text-[13px] font-bold"
                        style={{ top: '39mm', left: '158mm' }}
                      >
                        {sheet.SUB_TYPE}
                      </div>
                      <div
                        className="absolute text-[12px]"
                        style={{ top: '48.5mm', left: '100mm' }}
                      >
                        {evalCenterLabel}
                      </div>
                      <div
                        className="absolute text-[11px] leading-snug max-w-[95mm]"
                        style={{ top: '55.5mm', left: '100mm' }}
                      >
                        {sheet.PAPER_DISPLAY}
                      </div>
                      <div
                        className="absolute text-[12px]"
                        style={{ top: '67mm', left: '100mm' }}
                      >
                        {sheet.MM}
                      </div>

                      {/* 25 Serial Rows: Counter Foil + Foil */}
                      <div
                        className="absolute"
                        style={{ top: '99mm', left: '10mm' }}
                      >
                        {rows25.map((row, rIdx) => (
                          <div
                            key={rIdx}
                            className="flex items-center text-[12px] tracking-wider"
                            style={{ height: '6.1mm', lineHeight: '6.1mm' }}
                          >
                            <span style={{ width: '44mm' }}>
                              {row ? row.BCODE : ''}
                            </span>
                            <span style={{ marginLeft: '2mm' }}>
                              {row ? row.BCODE : ''}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                );
              }

              // Full Plain-Paper Printable Award Sheet
              return (
                <div
                  key={sheet.OMR_NO}
                  className="omr-sheet-page bg-white w-[210mm] min-h-[297mm] p-[10mm] shadow-2xl text-slate-900"
                >
                  <div className="border-2 border-rose-700/70 p-3 h-full flex flex-col justify-between">
                    <div>
                      <div className="text-center border-b border-rose-300 pb-2 mb-3">
                        <div className="text-sm font-bold text-rose-900">
                          {evalCenterLabel} — OMR Award Sheet (FOIL &amp; COUNTER FOIL)
                        </div>
                        <div className="text-xs font-mono font-bold mt-0.5">
                          Session : {sheet.ADM_SESSION}
                        </div>
                      </div>

                      <div className="grid grid-cols-12 gap-3 mb-3 text-xs border-b border-rose-200 pb-3">
                        <div className="col-span-4 border-r border-dashed border-rose-400 pr-3 space-y-1">
                          <div className="font-bold text-rose-800 text-[11px] uppercase">
                            Counter Foil
                          </div>
                          <div>
                            Sheet No.: <strong className="font-mono">{sheet.OMR_NO}</strong>
                          </div>
                          <div>
                            Subject Type: <strong>{sheet.SUB_TYPE}</strong>
                          </div>
                          <div>
                            Centre: <strong>{univCode}</strong>
                          </div>
                          <div>
                            Paper Code: <strong className="font-mono">{sheet.PAPER_CODE}</strong>
                          </div>
                          <div>
                            Max Marks: <strong>{sheet.MM}</strong>
                          </div>
                        </div>

                        <div className="col-span-2 flex flex-col items-center justify-center border-r border-dashed border-rose-400 pr-2">
                          <BarcodeSvg
                            value={sheet.OMR_NO}
                            height={36}
                            moduleWidth={1.1}
                            vertical
                          />
                          <span className="text-[10px] font-mono mt-1">{sheet.OMR_NO}</span>
                        </div>

                        <div className="col-span-6 space-y-1 pl-1">
                          <div className="flex justify-between">
                            <span>
                              Sheet No.: <strong className="font-mono text-sm">{sheet.OMR_NO}</strong>
                            </span>
                            <span>
                              Subject Type: <strong>{sheet.SUB_TYPE}</strong>
                            </span>
                          </div>
                          <div>
                            Evaluation Center: <strong>{evalCenterLabel}</strong>
                          </div>
                          <div>
                            Paper: <strong>{sheet.PAPER_DISPLAY}</strong>
                          </div>
                          <div className="flex gap-6">
                            <span>
                              Max Marks: <strong>{sheet.MM}</strong>
                            </span>
                            <span>
                              Min Marks: <strong>{sheet.PM}</strong>
                            </span>
                          </div>
                        </div>
                      </div>

                      <table className="w-full border-collapse text-[11px] font-mono">
                        <thead>
                          <tr className="bg-rose-50 text-rose-900 border border-rose-300">
                            <th className="py-1 px-1.5 border border-rose-300 w-8 text-center">Sr</th>
                            <th className="py-1 px-2 border border-rose-300">Counter Foil Code</th>
                            <th className="py-1 px-2 border border-rose-300 w-16 text-center">Marks</th>
                            <th className="py-1 px-1.5 border border-rose-300 w-8 text-center">Sr</th>
                            <th className="py-1 px-2 border border-rose-300">Foil Code / Roll No.</th>
                            <th className="py-1 px-2 border border-rose-300 w-16 text-center">Marks</th>
                            <th className="py-1 px-2 border border-rose-300 text-center">OMR Bubbles (Tens / Units)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows25.map((row, idx) => (
                            <tr key={idx} className="border border-rose-200">
                              <td className="py-1 px-1.5 border border-rose-200 text-center text-rose-800">
                                {String(idx + 1).padStart(2, '0')}
                              </td>
                              <td className="py-1 px-2 border border-rose-200 font-semibold">
                                {row ? row.BCODE : ''}
                              </td>
                              <td className="py-1 px-2 border border-rose-200" />
                              <td className="py-1 px-1.5 border border-rose-200 text-center text-rose-800">
                                {String(idx + 1).padStart(2, '0')}
                              </td>
                              <td className="py-1 px-2 border border-rose-200 font-semibold">
                                {row ? row.BCODE : ''}
                              </td>
                              <td className="py-1 px-2 border border-rose-200" />
                              <td className="py-1 px-2 border border-rose-200 text-[9px] text-rose-400 tracking-widest text-center">
                                (0)(1)(2)(3)(4)(5)(6)(7)(8)(9) | (0)(1)(2)(3)(4)(5)(6)(7)(8)(9)
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    <div className="pt-4 mt-3 border-t border-rose-200 flex justify-between text-[11px] text-slate-600">
                      <span>Examiner Sign: ____________________</span>
                      <span>Scrutinizer Sign: ____________________</span>
                      <span>Dy. Head Examiner: ____________________</span>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
