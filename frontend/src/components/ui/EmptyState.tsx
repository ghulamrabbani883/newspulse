
import type { ReactNode } from 'react'

interface EmptyStateProps {
  title: string
  description: string
  icon?: ReactNode
  action?: ReactNode
}

export function EmptyState({
  title,
  description,
  icon,
  action,
}: EmptyStateProps) {
  return (
    <div className="flex min-h-56 flex-col items-center justify-center gap-3 px-5 py-8 text-center">
      {icon && (
        <div className="grid size-12 place-items-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-300">
          {icon}
        </div>
      )}

      <h3 className="text-base font-semibold text-gray-900 dark:text-gray-100">
        {title}
      </h3>

      <p className="max-w-sm text-sm leading-relaxed text-gray-500 dark:text-gray-400">
        {description}
      </p>

      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}
