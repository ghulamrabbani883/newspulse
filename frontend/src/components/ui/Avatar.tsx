
import type { ImgHTMLAttributes } from 'react'

interface AvatarProps extends Omit<ImgHTMLAttributes<HTMLImageElement>, 'src'> {
  src?: string
  name: string
  size?: 'sm' | 'md' | 'lg'
}

const sizes = {
  sm: 'size-8 text-[10px]',
  md: 'size-10 text-xs',
  lg: 'size-12 text-sm',
}

export function Avatar({
  src,
  name,
  size = 'md',
  className = '',
  ...props
}: AvatarProps) {
  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')

  const classes = `inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-emerald-100 font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300 ${sizes[size]} ${className}`

  if (!src) {
    return (
      <span className={classes} role="img" aria-label={name}>
        {initials}
      </span>
    )
  }

  return (
    <img
      src={src}
      alt={name}
      className={`${classes} object-cover`}
      {...props}
    />
  )
}
