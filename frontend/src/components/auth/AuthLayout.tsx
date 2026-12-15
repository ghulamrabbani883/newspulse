
import type { ReactNode } from 'react'
import { Icon } from '../ui'

interface AuthLayoutProps {
  title: string
  subtitle: string
  children: ReactNode
  footer: ReactNode
}

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: AuthLayoutProps) {
  return (
    <main className="grid min-h-screen bg-white lg:grid-cols-2 dark:bg-gray-950">
      <section className="flex items-center justify-center px-5 py-12 sm:px-10">
        <div className="w-full max-w-md">
          <div className="mb-10 flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-xl bg-emerald-600 text-white">
              <Icon name="sparkles" size={21} />
            </span>
            <span className="font-display text-xl font-extrabold text-gray-950 dark:text-white">
              NewsPulse
            </span>
          </div>

          <div className="mb-8">
            <h1 className="font-display text-3xl font-extrabold tracking-tight text-gray-950 dark:text-white">
              {title}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-gray-500 dark:text-gray-400">
              {subtitle}
            </p>
          </div>

          {children}

          <div className="mt-7 text-center text-sm text-gray-500 dark:text-gray-400">
            {footer}
          </div>

          <p className="mt-12 text-center text-xs text-gray-400">
            © {new Date().getFullYear()} NewsPulse. Stay informed.
          </p>
        </div>
      </section>

      <aside className="relative hidden overflow-hidden bg-gradient-to-br from-emerald-900 via-emerald-800 to-teal-900 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-32 -top-32 size-96 rounded-full bg-emerald-400/10 blur-3xl" />
        <div className="absolute -bottom-32 -left-20 size-96 rounded-full bg-teal-300/10 blur-3xl" />

        <div className="relative">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-semibold">
            <Icon name="sparkles" size={14} />
            News, with perspective
          </span>
        </div>

        <div className="relative max-w-lg">
          <Icon name="sparkles" size={36} className="mb-6 text-emerald-300" />
          <h2 className="font-display text-4xl font-extrabold leading-tight tracking-tight">
            The world moves fast. Understanding it should feel effortless.
          </h2>
          <p className="mt-6 max-w-md text-base leading-relaxed text-emerald-100/80">
            Discover meaningful stories, explore different perspectives, and
            connect the dots with AI-powered research.
          </p>
        </div>

        <div className="relative flex items-center gap-2 text-xs text-emerald-100/70">
          <Icon name="compass" size={15} />
          Independent thinking starts with informed reading.
        </div>
      </aside>
    </main>
  )
}
