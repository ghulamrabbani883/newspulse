import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useToast } from '../context/ToastContext'
import { Button, Card, Icon } from '../components/ui'
import { aiApi } from '../lib/api'
import type {
  ResearchAnswer,
  SemanticSearchResponse,
} from '../types/ai'

export function AIResearchPage() {
  const showToast = useToast()
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] =
    useState<SemanticSearchResponse | null>(null)
  const [isSearching, setIsSearching] = useState(false)
  const [question, setQuestion] = useState('')
  const [researchAnswer, setResearchAnswer] =
    useState<ResearchAnswer | null>(null)
  const [isAsking, setIsAsking] = useState(false)

  const submitSearch = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setIsSearching(true)
    setSearchResults(null)

    try {
      setSearchResults(await aiApi.semanticSearch(searchQuery.trim()))
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to search article research.',
      )
    } finally {
      setIsSearching(false)
    }
  }

  const submitQuestion = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setIsAsking(true)
    setResearchAnswer(null)

    try {
      setResearchAnswer(await aiApi.ask(question.trim()))
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to answer this research question.',
      )
    } finally {
      setIsAsking(false)
    }
  }

  return (
    <section className="space-y-7">
      <header className="space-y-2">
        <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
          EVIDENCE-GROUNDED EXPLORATION
        </p>
        <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
          AI Research
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
          Search indexed articles or ask a question. Answers include links to
          the NewsPulse stories used as evidence.
        </p>
      </header>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card className="space-y-5">
          <div>
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">
              Semantic article search
            </h2>
            <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
              Find relevant passages by meaning, not only exact keywords.
            </p>
          </div>

          <form onSubmit={submitSearch} className="space-y-3">
            <label
              htmlFor="semantic-search"
              className="block text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Search the article index
            </label>
            <textarea
              id="semantic-search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              minLength={2}
              maxLength={500}
              required
              rows={3}
              placeholder="What are you researching?"
              className="w-full resize-y rounded-lg border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-950 dark:text-white"
            />
            <Button
              type="submit"
              loading={isSearching}
              disabled={isSearching || searchQuery.trim().length < 2}
              leftIcon={<Icon name="search" size={16} />}
            >
              Search articles
            </Button>
          </form>

          {searchResults && (
            <div aria-live="polite" className="space-y-3 border-t border-gray-200 pt-4 dark:border-gray-800">
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {searchResults.count} matching passage
                {searchResults.count === 1 ? '' : 's'}
              </p>
              {searchResults.results.length > 0 ? (
                searchResults.results.map((result) => (
                  <article
                    key={result.chunk_id}
                    className="rounded-lg border border-gray-200 p-4 dark:border-gray-800"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <Link
                        to={`/articles/${encodeURIComponent(result.article_slug)}`}
                        className="font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400 dark:hover:text-emerald-300"
                      >
                        {result.article_title}
                      </Link>
                      <span className="shrink-0 text-xs text-gray-400">
                        {Math.round(result.similarity * 100)}% match
                      </span>
                    </div>
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                      {result.excerpt}
                    </p>
                  </article>
                ))
              ) : (
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  No indexed article passages matched this search.
                </p>
              )}
            </div>
          )}
        </Card>

        <Card className="space-y-5">
          <div>
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">
              Ask about the news
            </h2>
            <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
              Get a concise answer grounded in indexed NewsPulse articles.
            </p>
          </div>

          <form onSubmit={submitQuestion} className="space-y-3">
            <label
              htmlFor="research-question"
              className="block text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Your research question
            </label>
            <textarea
              id="research-question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              minLength={2}
              maxLength={2000}
              required
              rows={3}
              placeholder="Ask a question about recent reporting..."
              className="w-full resize-y rounded-lg border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-950 dark:text-white"
            />
            <Button
              type="submit"
              loading={isAsking}
              disabled={isAsking || question.trim().length < 2}
              leftIcon={<Icon name="sparkles" size={16} />}
            >
              Research answer
            </Button>
          </form>

          {researchAnswer && (
            <div aria-live="polite" className="space-y-4 border-t border-gray-200 pt-4 dark:border-gray-800">
              <div
                className={`rounded-lg p-4 ${
                  researchAnswer.grounded
                    ? 'bg-emerald-50 dark:bg-emerald-950/30'
                    : 'bg-amber-50 dark:bg-amber-950/30'
                }`}
              >
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-gray-800 dark:text-gray-200">
                  {researchAnswer.answer}
                </p>
                {!researchAnswer.grounded && (
                  <p className="mt-3 text-xs font-medium text-amber-800 dark:text-amber-300">
                    This response could not be grounded in indexed articles.
                  </p>
                )}
              </div>

              {researchAnswer.sources.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-sm font-bold text-gray-900 dark:text-white">
                    Sources
                  </h3>
                  {researchAnswer.sources.map((source) => (
                    <article
                      key={source.chunk_id}
                      className="rounded-lg border border-gray-200 p-4 dark:border-gray-800"
                    >
                      <Link
                        to={`/articles/${encodeURIComponent(source.article_slug)}`}
                        className="font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400 dark:hover:text-emerald-300"
                      >
                        {source.article_title}
                      </Link>
                      <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                        {source.excerpt}
                      </p>
                    </article>
                  ))}
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
    </section>
  )
}
