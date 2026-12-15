
import type { HTMLAttributes } from 'react'

interface SkeletonProps extends HTMLAttributes<HTMLDivElement> {
  width?: string
  height?: string
  circle?: boolean
}

export function Skeleton({
  width = '100%',
  height = '16px',
  circle = false,
  className = '',
  style,
  ...props
}: SkeletonProps) {
  return (
    <div
      className={`animate-pulse bg-gray-200 dark:bg-gray-800 ${circle ? 'rounded-full' : 'rounded-md'} ${className}`}
      style={{ width, height, ...style }}
      aria-hidden="true"
      {...props}
    />
  )
}
