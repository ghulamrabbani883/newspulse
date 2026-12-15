
import { Button, Icon } from '../ui'

interface BriefingBannerProps {
  onExplore: () => void
}

export function BriefingBanner({ onExplore }: BriefingBannerProps) {
  return (
    <section className="relative isolate overflow-hidden rounded-2xl bg-gradient-to-br from-emerald-800 via-emerald-700 to-teal-800 p-6 text-white shadow-sm sm:p-8">
      <div className="pointer-events-none absolute -right-16 -top-24 -z-10 size-72 rounded-full bg-white/10 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-32 right-1/3 -z-10 size-64 rounded-full bg-teal-300/10 blur-3xl" />

      <div className="relative flex flex-col justify-between gap-6 md:flex-row md:items-center">
        <div className="max-w-2xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-semibold text-emerald-50">
            <Icon name="sparkles" size={14} />
            AI-powered daily briefing
          </div>

          <h2 className="font-display text-2xl font-extrabold leading-tight tracking-tight sm:text-3xl">
            Understand the stories
            <br className="hidden sm:block" /> behind the headlines.
          </h2>

          <p className="mt-3 max-w-xl text-sm leading-relaxed text-emerald-50/85 sm:text-base">
            Explore key developments, connect related events, and get a
            clearer picture of what's happening around the world.
          </p>

          <Button
            variant="secondary"
            onClick={onExplore}
            className="mt-6 border-white/20 bg-white text-emerald-800 hover:bg-emerald-50"
            rightIcon={<Icon name="arrow-up-right" size={16} />}
          >
            Explore AI Research
          </Button>
        </div>

        <div className="hidden shrink-0 md:grid md:size-36 md:place-items-center">
          <div className="grid size-28 place-items-center rounded-3xl border border-white/20 bg-white/10 shadow-2xl shadow-emerald-950/20 backdrop-blur-sm">
            <Icon name="sparkles" size={58} />
          </div>
        </div>
      </div>
    </section>
  )
}
