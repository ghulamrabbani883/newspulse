import { Link } from 'react-router-dom'

const helpTopics = [
  {
    title: 'Find stories',
    description:
      'Browse recent coverage and search articles from publishers across NewsPulse.',
    link: '/discover',
    linkText: 'Explore stories',
  },
  {
    title: 'Personalize your reading',
    description:
      'Catch up with your For you feed or return to articles you have bookmarked.',
    link: '/feed',
    linkText: 'Open your feed',
  },
  {
    title: 'Manage email digests',
    description:
      'Choose whether NewsPulse sends email digests from your account preferences.',
    link: '/settings',
    linkText: 'Open preferences',
  },
]

export function HelpCenterPage() {
  return (
    <section className="space-y-6">
      <header className="space-y-2">
        <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
          NEWS PULSE SUPPORT
        </p>
        <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
          Help center
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
          Quick links to the main NewsPulse features and account preferences.
        </p>
      </header>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {helpTopics.map((topic) => (
          <article
            key={topic.title}
            className="rounded-xl border border-gray-200 bg-white p-5 dark:border-gray-800 dark:bg-gray-900"
          >
            <h2 className="font-semibold text-gray-900 dark:text-white">
              {topic.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-gray-500 dark:text-gray-400">
              {topic.description}
            </p>
            <Link
              to={topic.link}
              className="mt-4 inline-flex text-sm font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400 dark:hover:text-emerald-300"
            >
              {topic.linkText}
            </Link>
          </article>
        ))}
      </div>
    </section>
  )
}
