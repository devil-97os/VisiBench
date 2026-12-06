export interface Breakdown {
  name: string
  total: number
  correct: number
  accuracy: number | null
}

export interface ModelAnalytics {
  id: string
  name: string
  provider: string
  color: string
  available: boolean
  completed: number
  expected: number
  correct: number
  incorrect: number
  accuracy: number | null
  completed_accuracy: number | null
  shared_accuracy: number | null
  progress: number | null
  status: 'complete' | 'partial' | 'pending'
  mean_latency: number | null
  median_latency: number | null
  difficulty: Breakdown[]
  visual_type: Breakdown[]
  category: Breakdown[]
  domain: Breakdown[]
}

export interface Analytics {
  models: ModelAnalytics[]
  total_predictions: number
  expected_predictions: number
  model_configurations: number
  completed_benchmarks: number
  shared_sample_count: number
  updated_at: string
}

export interface DatasetSummary {
  generated_images: number
  verified_questions: number
  dataset_available: boolean
  questions_available: boolean
}
