
import type { InputHTMLAttributes, ReactNode } from 'react'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
  hint?: string
  leftElement?: ReactNode
  rightElement?: ReactNode
}

export function Input({
  label,
  error,
  hint,
  leftElement,
  rightElement,
  id,
  className = '',
  ...props
}: InputProps) {
  const inputId = id ?? props.name

  return (
    <div className="flex flex-col gap-1.5">
      {label && inputId && (
        <label
          htmlFor={inputId}
          className="text-sm font-semibold text-gray-700 dark:text-gray-200"
        >
          {label}
        </label>
      )}

      <div
        className={`flex min-h-11 items-center gap-2 rounded-lg border bg-white px-3 transition focus-within:ring-2 dark:bg-gray-900 ${
          error
            ? 'border-red-500 focus-within:ring-red-100'
            : 'border-gray-200 focus-within:border-emerald-500 focus-within:ring-emerald-100 dark:border-gray-700 dark:focus-within:ring-emerald-950'
        }`}
      >
        {leftElement && (
          <span className="shrink-0 text-gray-400">{leftElement}</span>
        )}

        <input
          id={inputId}
          className={`min-w-0 flex-1 bg-transparent text-sm text-gray-900 outline-none placeholder:text-gray-400 dark:text-gray-100 ${className}`}
          aria-invalid={Boolean(error)}
          aria-describedby={
            error && inputId
              ? `${inputId}-error`
              : hint && inputId
                ? `${inputId}-hint`
                : undefined
          }
          {...props}
        />

        {rightElement && (
          <span className="shrink-0 text-gray-400">{rightElement}</span>
        )}
      </div>

      {error && (
        <span id={inputId ? `${inputId}-error` : undefined} className="text-xs text-red-600">
          {error}
        </span>
      )}

      {!error && hint && (
        <span id={inputId ? `${inputId}-hint` : undefined} className="text-xs text-gray-500">
          {hint}
        </span>
      )}
    </div>
  )
}
