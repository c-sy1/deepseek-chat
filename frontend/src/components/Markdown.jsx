import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import rehypeHighlight from 'rehype-highlight'
import CodeBlock from './CodeBlock'
import { safeUrl } from '../utils/format'

function extractText(node) {
  if (node === null || node === undefined || node === false) return ''
  if (typeof node === 'string' || typeof node === 'number') return String(node)
  if (Array.isArray(node)) return node.map(extractText).join('')
  if (typeof node === 'object' && node.props) return extractText(node.props.children)
  return ''
}

function PreBlock({ children }) {
  const codeElement = Array.isArray(children) ? children[0] : children
  const className = codeElement?.props?.className || ''
  const language = /language-([\w-]+)/.exec(className)?.[1] || 'text'
  const code = extractText(codeElement?.props?.children)
  return (
    <CodeBlock language={language} code={code}>
      {codeElement}
    </CodeBlock>
  )
}

function Link({ href, children }) {
  const url = safeUrl(href)
  if (!url) return <span>{children}</span>
  return (
    <a href={url} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  )
}

export default function Markdown({ content, streaming = false }) {
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeHighlight, { detect: true, ignoreMissing: true }]]}
        components={{
          pre: PreBlock,
          a: Link,
          table: ({ children }) => (
            <div className="md-table">
              <table>{children}</table>
            </div>
          ),
        }}
      >
        {content || ''}
      </ReactMarkdown>
      {streaming ? <span className="cursor-blink" aria-hidden="true" /> : null}
    </div>
  )
}
