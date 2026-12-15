
import { Button, Icon } from '../ui'

interface WelcomeSectionProps {
  activePage: string
  onCustomize: () => void
}

function getGreeting() {
  const hour = new Date().getHours()

  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

function getFormattedDate() {
  return new Intl.DateTimeFormat('en', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  }).format(new Date())
}

export function WelcomeSection({
  activePage,
  onCustomize,
}: WelcomeSectionProps) {
  return (
    <section className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
      <div>
        <div className="mb-2 flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
          <Icon name="sun" size={16} />
          <span>{getFormattedDate()}</span>
        </div>

        <h1 className="font-display text-2xl font-extrabold tracking-tight text-gray-950 sm:text-3xl dark:text-white">
          {activePage === 'Overview'
            ? `${getGreeting()}, welcome back.`
            : activePage}
        </h1>

        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-gray-500 sm:text-base dark:text-gray-400">
          Stay informed, discover meaningful perspectives, and make sense of
          the stories shaping the world.
        </p>
      </div>

      <Button
        variant="secondary"
        size="md"
        onClick={onCustomize}
        leftIcon={<Icon name="settings" size={16} />}
        className="shrink-0 self-start sm:self-auto"
      >
        Customize
      </Button>
    </section>
  )
}
