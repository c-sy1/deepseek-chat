import { useEffect, useRef } from 'react'
import MessageItem from './MessageItem'

export default function MessageList({ messages, streaming }) {
  const listRef = useRef(null)
  const stickRef = useRef(true)

  useEffect(() => {
    const scroller = listRef.current?.closest('.chat-body')
    if (!scroller) return undefined
    const handleScroll = () => {
      stickRef.current = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80
    }
    scroller.addEventListener('scroll', handleScroll)
    return () => scroller.removeEventListener('scroll', handleScroll)
  }, [])

  useEffect(() => {
    if (!stickRef.current) return
    const scroller = listRef.current?.closest('.chat-body')
    if (scroller) scroller.scrollTop = scroller.scrollHeight
  }, [messages, streaming?.content, streaming?.reasoning, streaming?.status])

  return (
    <div className="message-list" ref={listRef}>
      {messages.map((message) => (
        <MessageItem key={message.id} message={message} />
      ))}
      {streaming ? <MessageItem key={`streaming-${streaming.messageId || 'new'}`} message={streaming} streaming /> : null}
    </div>
  )
}
