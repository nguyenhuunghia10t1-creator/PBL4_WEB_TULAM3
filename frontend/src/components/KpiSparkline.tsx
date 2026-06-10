import { useHistoryPower } from "../hooks/useHistoryPower";
import type { HistoryPoint } from "../types/hmi";

type Metric = "P_total" | "E_total";

interface Props {
  metric: Metric;
}

const W = 96;
const H = 30;
const PAD = 2;

function buildPaths(points: HistoryPoint[], metric: Metric): { line: string; area: string } | null {
  const values = points.map((p) => p[metric]);
  const valid = values.filter((v): v is number => v !== null && v !== undefined && Number.isFinite(v));
  if (valid.length < 2) return null;

  const min = Math.min(...valid);
  const max = Math.max(...valid);
  const range = max - min || 1;
  const innerH = H - PAD * 2;
  const innerW = W - PAD * 2;
  const n = values.length;
  const stepX = n > 1 ? innerW / (n - 1) : 0;

  const linePts: string[] = [];
  const areaPts: string[] = [];
  let lastValid = false;

  values.forEach((v, i) => {
    if (v === null || v === undefined || !Number.isFinite(v)) {
      lastValid = false;
      return;
    }
    const x = PAD + i * stepX;
    const y = PAD + innerH - ((v - min) / range) * innerH;
    if (!lastValid) {
      linePts.push(`M${x.toFixed(1)} ${y.toFixed(1)}`);
      if (areaPts.length === 0) {
        areaPts.push(`M${x.toFixed(1)} ${(PAD + innerH).toFixed(1)}`);
        areaPts.push(`L${x.toFixed(1)} ${y.toFixed(1)}`);
      } else {
        areaPts.push(`M${x.toFixed(1)} ${y.toFixed(1)}`);
      }
    } else {
      linePts.push(`L${x.toFixed(1)} ${y.toFixed(1)}`);
      areaPts.push(`L${x.toFixed(1)} ${y.toFixed(1)}`);
    }
    lastValid = true;
  });

  if (linePts.length === 0) return null;

  const lastX = PAD + (n - 1) * stepX;
  areaPts.push(`L${lastX.toFixed(1)} ${(PAD + innerH).toFixed(1)} Z`);

  return {
    line: linePts.join(" "),
    area: areaPts.join(" "),
  };
}

export function KpiSparkline({ metric }: Props) {
  const { points, loading, error } = useHistoryPower({
    start: "-24h",
    end: "now()",
    interval: "24m",
  });

  if (loading || error) {
    return <span className="hmi-kpi-spark" aria-hidden="true" />;
  }

  const paths = buildPaths(points, metric);
  if (!paths) {
    return <span className="hmi-kpi-spark" aria-hidden="true" />;
  }

  return (
    <span className="hmi-kpi-spark" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
        <path className="hmi-kpi-spark-area" d={paths.area} />
        <path className="hmi-kpi-spark-line" d={paths.line} />
      </svg>
    </span>
  );
}
