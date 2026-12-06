import {
  Database,
  ScanEye,
  Activity,
  BrainCircuit,
  Radio,
  Timer,
  AlertCircle,
  LoaderCircle,
} from 'lucide-react'

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  Legend,
} from 'recharts'

import { useAnalytics } from '../hooks/useAnalytics'

const tooltipStyle = {
  backgroundColor: '#231e27',
  border: '1px solid #3b303e',
  borderRadius: '8px',
  color: '#f8eff6',
}

const formatPercent = (value: number | null) =>
  value === null ? '—' : `${value.toFixed(1)}%`

const formatName = (name: string) =>
  name
    .replaceAll('_', ' ')
    .replace(/\b\w/g, char => char.toUpperCase())

export default function Dashboard() {
  const { data, dataset, loading, error, connected } =
    useAnalytics()

  if (loading && !data) {
    return (
      <div className="flex min-h-[400px] items-center justify-center gap-3 text-app-muted">
        <LoaderCircle className="animate-spin text-app-accent" />
        Loading experiment data...
      </div>
    )
  }

  if (!data) {
    return (
      <div className="rounded-xl border border-app-border bg-app-surface p-8">
        <AlertCircle className="mb-4 text-app-danger" />
        <h2 className="font-semibold">Backend unavailable</h2>
        <p className="mt-2 text-sm text-app-muted">
          {error || 'Start the FastAPI server on port 8000.'}
        </p>
      </div>
    )
  }

  const models = data.models

  const stats = [
    {
      label: 'Discovered images',
      value: dataset?.generated_images ?? '—',
      description: 'Image files in dataset storage',
      icon: Database,
    },
    {
      label: 'Verified questions',
      value: dataset?.verified_questions ?? '—',
      description: 'Diagnostic development dataset',
      icon: ScanEye,
    },
    {
      label: 'Diagnostic predictions',
      value: data.total_predictions,
      description: `Of ${data.expected_predictions} planned`,
      icon: Activity,
    },
    {
      label: 'Model configurations',
      value: data.model_configurations,
      description: `${data.completed_benchmarks} completed benchmarks`,
      icon: BrainCircuit,
    },
  ]

  const progress = data.expected_predictions
    ? data.total_predictions / data.expected_predictions * 100
    : 0

  const shortName = (id: string) => {
    const names: Record<string, string> = {
      gemini: 'Gemini',
      groq: 'Groq',
      qwen: 'Qwen VL',
      smol_base: 'Smol Base',
      smol_adapted: 'Smol LoRA',
    }

    return names[id] || id
  }

  const accuracyData = models.map(model => ({
    name: shortName(model.id),
    accuracy: model.shared_accuracy,
    color: model.color,
  }))

  const latencyData = models.map(model => ({
    name: shortName(model.id),
    latency: model.mean_latency,
    color: model.color,
  }))

  const difficultyData = ['easy', 'medium', 'hard'].map(level => ({
    name: formatName(level),
    ...Object.fromEntries(
      models.map(model => [
        model.id,
        model.difficulty.find(item => item.name === level)
          ?.accuracy ?? null,
      ]),
    ),
  }))

  const visualTypes = Array.from(
    new Set(
      models.flatMap(model =>
        model.visual_type.map(item => item.name),
      ),
    ),
  )

  const visualData = visualTypes.map(type => ({
    name: formatName(type),
    ...Object.fromEntries(
      models.map(model => [
        model.id,
        model.visual_type.find(item => item.name === type)
          ?.accuracy ?? null,
      ]),
    ),
  }))

  const categories = Array.from(
    new Set(
      models.flatMap(model =>
        model.category.map(item => item.name),
      ),
    ),
  )

  const panel =
    'min-w-0 rounded-xl border border-app-border bg-app-surface p-5'

  return (
    <div className="space-y-5">

      {/* Live connection status */}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm">
          <Radio
            size={17}
            className={
              connected
                ? 'animate-pulse text-app-success'
                : 'text-app-warning'
            }
          />

          <span className={
            connected ? 'text-app-success' : 'text-app-warning'
          }>
            {connected ? 'Recorded evaluation data' : 'Showing last saved data'}
          </span>
        </div>

        <span className="text-xs text-app-muted">
          Last updated: {new Date(data.updated_at).toLocaleTimeString()}
        </span>
      </div>

      {/* Metric cards */}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map(({ label, value, description, icon: Icon }) => (
          <div key={label} className={panel}>
            <div className="mb-4 flex items-center justify-between gap-2">
              <span className="text-sm text-app-muted">
                {label}
              </span>
              <Icon size={19} className="shrink-0 text-app-accent" />
            </div>

            <p className="text-3xl font-semibold tabular-nums">
              {value}
            </p>

            <p className="mt-2 text-xs text-app-muted">
              {description}
            </p>
          </div>
        ))}
      </div>

      {/* Overall benchmark progress */}

      <div className={panel}>
        <div className="mb-4 flex justify-between">
          <div>
            <h2 className="font-semibold">Benchmark progress</h2>
            <p className="mt-1 text-xs text-app-muted">
              Primary diagnostic evaluation
            </p>
          </div>

          <span className="text-lg font-semibold text-app-accent">
            {progress.toFixed(1)}%
          </span>
        </div>

        <div className="h-2.5 overflow-hidden rounded-full bg-app-border">
          <div
            className="h-full rounded-full bg-app-accent transition-all duration-700"
            style={{ width: `${Math.min(progress, 100)}%` }}
          />
        </div>

        <div className="mt-3 flex justify-between text-xs text-app-muted">
          <span>{data.total_predictions} predictions recorded</span>
          <span>{data.expected_predictions} planned</span>
        </div>
      </div>

      {/* Individual model performance */}

      <div className={panel}>
        <h2 className="font-semibold">Model performance</h2>
        <p className="mb-6 mt-1 text-xs text-app-muted">
          Accuracy on each model's completed predictions
        </p>

        <div className="space-y-6">
          {models.map(model => (
            <div key={model.id}>
              <div className="mb-2 flex items-center justify-between gap-2">
                <div className="flex items-center gap-3">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: model.color }}
                  />
                  <div>
                    <p className="text-sm font-medium">
                      {model.name}
                    </p>
                    <p className="text-xs text-app-muted">
                      {model.provider}
                    </p>
                  </div>
                </div>

                <div className="text-right">
                  <p className="font-semibold tabular-nums"
                    style={{ color: model.color }}>
                    {formatPercent(model.completed_accuracy)}
                  </p>
                  <p className="text-xs text-app-muted">
                    {model.correct}/{model.completed} correct
                  </p>
                </div>
              </div>

              <div className="h-2 overflow-hidden rounded-full bg-app-border">
                <div
                  className="h-full rounded-full transition-all duration-700"
                  style={{
                    width: `${model.completed_accuracy ?? 0}%`,
                    backgroundColor: model.color,
                  }}
                />
              </div>

              <div className="mt-2 flex justify-between text-xs text-app-muted">
                <span>
                  {model.completed}/{model.expected} evaluated
                </span>
                <span className={
                  model.status === 'complete'
                    ? 'text-app-success'
                    : 'text-app-warning'
                }>
                  {formatName(model.status)}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Fair comparison and latency */}

      <div className="grid gap-5 xl:grid-cols-2">

        <div className={panel}>
          <h2 className="font-semibold">Fair model comparison</h2>
          <p className="mb-5 mt-1 text-xs text-app-muted">
            Accuracy on {data.shared_sample_count} identical tasks
          </p>

          {data.shared_sample_count > 0 ? (
            <ResponsiveContainer width="100%" height={270}>
              <BarChart data={accuracyData}>
                <CartesianGrid
                  stroke="#3b303e"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="name"
                  tick={{ fill: '#ad9bad', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fill: '#ad9bad', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={tooltipStyle}
                  cursor={false}
                />
                <Bar
                  dataKey="accuracy"
                  name="Shared accuracy (%)"
                  radius={[5, 5, 0, 0]}
                  isAnimationActive={false}
                  activeBar={false}
                >
                  {accuracyData.map(item => (
                    <Cell key={item.name} fill={item.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-[270px] items-center justify-center text-sm text-app-muted">
              No matching tasks verified across all configurations.
            </div>
          )}
        </div>

        <div className={panel}>
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Inference latency</h2>
            <Timer size={18} className="text-app-accent" />
          </div>
          <p className="mb-5 mt-1 text-xs text-app-muted">
            Mean recorded response time in seconds
          </p>

          <ResponsiveContainer width="100%" height={270}>
            <BarChart data={latencyData}>
              <CartesianGrid
                stroke="#3b303e"
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="name"
                tick={{ fill: '#ad9bad', fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                unit="s"
                tick={{ fill: '#ad9bad', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={tooltipStyle}
                cursor={false}
              />
              <Bar
                dataKey="latency"
                name="Mean latency (s)"
                radius={[5, 5, 0, 0]}
                isAnimationActive={false}
                activeBar={false}
              >
                {latencyData.map(item => (
                  <Cell key={item.name} fill={item.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Grouped performance charts */}

      <div className="grid gap-5 xl:grid-cols-2">
        {[
          {
            title: 'Difficulty analysis',
            description: 'Easy, medium and hard reasoning tasks',
            rows: difficultyData,
          },
          {
            title: 'Visual type analysis',
            description: 'Performance across charts and tables',
            rows: visualData,
          },
        ].map(chart => (
          <div key={chart.title} className={panel}>
            <h2 className="font-semibold">{chart.title}</h2>

            <p className="mb-5 mt-1 text-xs text-app-muted">
              {chart.description}
            </p>

            <ResponsiveContainer width="100%" height={290}>
              <BarChart data={chart.rows}>
                <CartesianGrid
                  stroke="#3b303e"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="name"
                  tick={{ fill: '#ad9bad', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fill: '#ad9bad', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={tooltipStyle} cursor={false} />
                <Legend
                  wrapperStyle={{ fontSize: 10 }}
                  iconType="circle"
                  iconSize={7}
                />

                {models.map(model => (
                  <Bar
                    key={model.id}
                    dataKey={model.id}
                    name={shortName(model.id)}
                    fill={model.color}
                    radius={[3, 3, 0, 0]}
                    isAnimationActive={false}
                    activeBar={false}
                  />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        ))}
      </div>

      {/* Capability heatmap */}

      <div className={panel}>
        <h2 className="font-semibold">
          Reasoning capability heatmap
        </h2>
        <p className="mb-5 mt-1 text-xs text-app-muted">
          Identify strengths and weaknesses across task categories
        </p>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[650px] border-separate border-spacing-2">
            <thead>
              <tr>
                <th className="p-2 text-left text-xs font-medium text-app-muted">
                  Capability
                </th>
                {models.map(model => (
                  <th
                    key={model.id}
                    className="p-2 text-center text-xs font-medium"
                    style={{ color: model.color }}
                  >
                    {shortName(model.id)}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {categories.map(category => (
                <tr key={category}>
                  <td className="p-2 text-sm text-app-muted">
                    {formatName(category)}
                  </td>

                  {models.map(model => {
                    const result = model.category.find(
                      item => item.name === category,
                    )

                    const accuracy = result?.accuracy ?? null

                    return (
                      <td
                        key={model.id}
                        className="rounded-md p-3 text-center"
                        style={{
                          backgroundColor:
                            accuracy === null
                              ? '#3b303e'
                              : `rgba(243, 168, 203, ${0.07 + accuracy / 100 * 0.85})`,
                          color:
                            accuracy !== null && accuracy >= 65
                              ? '#141216'
                              : '#f8eff6',
                        }}
                      >
                        <div className="text-sm font-semibold tabular-nums">
                          {formatPercent(accuracy)}
                        </div>
                        <div className="mt-1 text-[10px] opacity-75">
                          {result
                            ? `${result.correct}/${result.total}`
                            : 'No data'}
                        </div>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-end gap-3 text-xs text-app-muted">
          Low
          {[0.07, 0.25, 0.45, 0.65, 0.92].map(opacity => (
            <span
              key={opacity}
              className="h-3 w-7 rounded-sm"
              style={{
                backgroundColor: `rgba(243,168,203,${opacity})`,
              }}
            />
          ))}
          High
        </div>
      </div>

      <div className="rounded-lg border border-app-border p-4 text-xs leading-relaxed text-app-muted">
        <span className="font-medium text-app-accent">
          Evaluation methodology:
        </span>{' '}
        Partial benchmark accuracy may change as additional predictions
        arrive. Difficulty, visual type and capability charts describe
        each model's evaluated subset. Use the fair comparison chart
        for accuracy on identical tasks. Diagnostic results are not
        held-out benchmark results.
      </div>

    </div>
  )
}