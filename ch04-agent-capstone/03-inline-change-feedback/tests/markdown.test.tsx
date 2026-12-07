import { strict as assert } from 'node:assert';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MarkdownAnswer, safeLink } from '../src/components/MarkdownAnswer';
const source = readFileSync(new URL('../examples/markdown/answer.md', import.meta.url), 'utf8');
const render = (text: string) => renderToStaticMarkup(createElement(MarkdownAnswer, {text,linkErrorLabel:'Link failed'}));
test('CommonMark/GFM structure preserves source and code indentation', () => {
  const html = render(source);
  for (const tag of ['h1','strong','em','del','ol','ul','blockquote','pre','code','table','input']) assert.ok(html.includes('<'+tag), tag);
  assert.ok(html.includes('    return'));
  assert.ok(html.includes('disabled=""'));
  assert.equal(source,readFileSync(new URL('../examples/markdown/answer.md',import.meta.url),'utf8'));
});
test('raw HTML, images and unsafe URLs never become active content', () => {
  const html = render(source);
  assert.ok(!/<(?:script|img|iframe)\b/.test(html));
  assert.ok(!html.includes('href="javascript:'));
  assert.ok(html.includes('target="_blank"'));
  for (const url of ['javascript:alert(1)','file:///tmp/a','data:text/html,test','/relative','//example.com','https://u:p@example.com']) assert.equal(safeLink(url),'');
  assert.equal(safeLink('https://openai.com'),'https://openai.com/');
});
test('every incomplete Markdown prefix renders, including a stopped open fence', () => {
  for(let i=0;i<=source.length;i++) assert.doesNotThrow(()=>render(source.slice(0,i)));
  const stopped=source.slice(0,source.indexOf('    return')+10);
  assert.ok(render(stopped).includes('<pre>'));
  assert.ok(!render(stopped).includes('```'));
});

test('separate streamed assistant items keep a table outside the preceding list', () => {
  const html = renderToStaticMarkup(createElement(MarkdownAnswer, {
    text: '1. Original streamed response.\n\n| Decision | Next action |\n|---|---|\n| Keep | Test |',
    linkErrorLabel: 'Failed',
  }));
  assert.match(html, /<table>/);
  assert.match(html, /<\/ol>[\s\S]*<table>/);
});
