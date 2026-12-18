import {useState} from 'react'
import Markdown from 'react-markdown'
import gfm from 'remark-gfm'
import {Copy,Check} from 'lucide-react'
import hljs from 'highlight.js/lib/common'
import 'highlight.js/styles/github-dark.css'

function Snippet({children}) {
  const [label,setLabel]=useState('Copy code')
  const code=String(children.props.children).replace(/\n$/,'')
  const lang=children.props.className?.replace(/^language-/,'') || 'text'
  async function copy(){
    try {await navigator.clipboard.writeText(code);setLabel('Copied')}
    catch {setLabel('Select and copy manually')}
    setTimeout(()=>setLabel('Copy code'),2200)
  }
  return <section className="snippet">
    <header><span>{lang}</span><button onClick={copy}>{label==='Copied'?<Check size={14}/>:<Copy size={14}/>}{label}</button></header>
    <pre>{hljs.getLanguage(lang) && code.length<60000 ?
      <code dangerouslySetInnerHTML={{__html:hljs.highlight(code,{language:lang}).value}}/> :
      <code>{code}</code>}</pre>
  </section>
}
const components={pre:Snippet,img:({alt})=><span>{alt}</span>,a:({children,href})=>/^https?:\/\//i.test(href||'')?<a href={href} target="_blank" rel="noopener noreferrer">{children}</a>:<span>{children}</span>}
export default function Answer({text}){
  return <div className="answer"><Markdown remarkPlugins={[gfm]} components={components}>{text}</Markdown></div>
}
