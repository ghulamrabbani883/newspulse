
import type { Article } from '../../types/article'
import { Link } from 'react-router-dom'
import { Avatar, Badge, Card, Icon } from '../ui'

interface StoryCardProps {
  article: Article
}

function formatPublishedDate(article: Article) {
  const date = new Date(article.published_at ?? article.created_at)

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable'
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
  }).format(date)
}

export function StoryCard({ article }: StoryCardProps) {
  const category = article.topics[0]?.name ?? article.language.toUpperCase()
  const topic = article.topics[0]

  return (
    <Card padding="md" hoverable className="flex min-h-56 flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        {topic ? (
          <Link
            to={`/discover?topic_id=${encodeURIComponent(topic.id)}`}
            aria-label={`Discover more about ${topic.name}`}
          >
            <Badge className="transition-colors hover:bg-emerald-100 hover:text-emerald-800 dark:hover:bg-emerald-950 dark:hover:text-emerald-300">
              {category}
            </Badge>
          </Link>
        ) : (
          <Badge>{category}</Badge>
        )}

        <span className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-400">
          <Icon name="clock" size={13} />
          {formatPublishedDate(article)}
        </span>
      </div>

      <div>
        <h3 className="text-sm font-semibold leading-relaxed">
          <Link
            to={`/articles/${encodeURIComponent(article.slug)}`}
            className="text-gray-900 transition-colors hover:text-emerald-600 dark:text-gray-100 dark:hover:text-emerald-400"
          >
            {article.title}
          </Link>
        </h3>

        {article.summary && (
          <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-gray-500 dark:text-gray-400">
            {article.summary}
          </p>
        )}
      </div>

      <div className="mt-auto flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs font-medium text-gray-500 dark:text-gray-400">
          <Avatar name={article.publisher.name} size="sm" />
          <span className="line-clamp-1">{article.publisher.name}</span>
        </div>

        <Link
          to={`/articles/${encodeURIComponent(article.slug)}`}
          aria-label={`Read ${article.title}`}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-semibold text-gray-600 transition-colors hover:bg-gray-100 hover:text-emerald-700 dark:text-gray-300 dark:hover:bg-gray-800 dark:hover:text-emerald-300"
        >
          Read article
          <Icon name="arrow-up-right" size={15} />
        </Link>
      </div>
    </Card>
  )
}
