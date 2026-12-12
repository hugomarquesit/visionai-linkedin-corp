import { Box, Typography } from '@mui/material';
import { useMemo } from 'react';

export interface LineSeries {
  name: string;
  color: string;
  values: number[];
}

interface LineChartProps {
  labels: string[];
  series: LineSeries[];
}

const WIDTH = 640;
const HEIGHT = 240;
const PADDING = { top: 16, right: 16, bottom: 28, left: 44 };

export default function LineChart({ labels, series }: LineChartProps) {
  const innerWidth = WIDTH - PADDING.left - PADDING.right;
  const innerHeight = HEIGHT - PADDING.top - PADDING.bottom;

  const maxValue = useMemo(
    () => Math.max(1, ...series.flatMap((s) => s.values).map((v) => Math.abs(v))),
    [series],
  );

  const count = Math.max(labels.length, ...series.map((s) => s.values.length));
  const stepX = count > 1 ? innerWidth / (count - 1) : 0;

  const { paths, points } = useMemo(() => {
    const points = series.map((s) =>
      s.values.map((value, index) => ({
        x: PADDING.left + index * stepX,
        y: PADDING.top + innerHeight - (Math.abs(value) / maxValue) * innerHeight,
        value,
      })),
    );
    const paths = points.map((seriesPoints) =>
      seriesPoints.map((point, index) => `${index === 0 ? 'M' : 'L'}${point.x},${point.y}`).join(' '),
    );
    return { paths, points };
  }, [series, stepX, maxValue, innerHeight]);

  const labelEvery = Math.max(1, Math.ceil(labels.length / 8));

  return (
    <Box>
      <Box sx={{ overflowX: 'auto' }}>
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          width="100%"
          role="img"
          aria-label="Gráfico de linhas"
          style={{ minWidth: 320, display: 'block' }}
        >
          {Array.from({ length: 5 }, (_, i) => {
            const ratio = i / 4;
            const y = PADDING.top + innerHeight * ratio;
            return (
              <g key={i}>
                <line x1={PADDING.left} x2={WIDTH - PADDING.right} y1={y} y2={y} stroke="divider" strokeDasharray="3 3" />
                <text x={PADDING.left - 8} y={y + 4} textAnchor="end" fontSize={11} fill="text.secondary">
                  {Math.round(maxValue * (1 - ratio))}
                </text>
              </g>
            );
          })}
          {labels.map((label, index) =>
            index % labelEvery === 0 || index === labels.length - 1 ? (
              <text
                key={index}
                x={PADDING.left + index * stepX}
                y={HEIGHT - PADDING.bottom + 14}
                textAnchor="middle"
                fontSize={11}
                fill="text.secondary"
              >
                {label}
              </text>
            ) : null,
          )}
          {paths.map((path, seriesIndex) =>
            path ? (
              <path key={seriesIndex} d={path} fill="none" stroke={series[seriesIndex].color} strokeWidth={2} strokeLinejoin="round" />
            ) : null,
          )}
          {points.map((seriesPoints, seriesIndex) =>
            seriesPoints.map((point, index) => (
              <circle key={`${seriesIndex}-${index}`} cx={point.x} cy={point.y} r={3} fill={series[seriesIndex].color}>
                <title>{`${series[seriesIndex].name}: ${point.value}`}</title>
              </circle>
            )),
          )}
        </svg>
      </Box>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, mt: 1 }}>
        {series.map((s) => (
          <Box key={s.name} sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <Box component="span" sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: s.color }} />
            <Typography variant="caption" color="text.secondary">
              {s.name}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  );
}
