import { useEffect, useState } from 'react'
import type {
  Analytics,
  DatasetSummary,
} from '../types/analytics'

export function useAnalytics(interval = 5000) {
  const [data, setData] = useState<Analytics | null>(null)
  const [dataset, setDataset] = useState<DatasetSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const controller = new AbortController()

    async function refresh() {
      try {
        const [analyticsResponse, datasetResponse] =
          await Promise.all([
            fetch('/api/analytics', {
              signal: controller.signal,
            }),
            fetch('/api/dataset/summary', {
              signal: controller.signal,
            }),
          ])

        if (!analyticsResponse.ok || !datasetResponse.ok) {
          throw new Error('Backend request failed')
        }

        const analyticsData = await analyticsResponse.json()
        const datasetData = await datasetResponse.json()

        if (active) {
          setData(analyticsData)
          setDataset(datasetData)
          setError(null)
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : 'Unable to connect to backend',
          )
        }
      } finally {
        if (active) {
          setLoading(false)
          timer = setTimeout(refresh, interval)
        }
      }
    }

    refresh()

    return () => {
      active = false
      clearTimeout(timer)
      controller.abort()
    }
  }, [interval])

  return {
    data,
    dataset,
    loading,
    error,
    connected: data !== null && error === null,
  }
}
