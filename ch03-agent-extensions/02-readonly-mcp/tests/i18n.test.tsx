import { test } from 'node:test';
import { strict as assert } from 'node:assert';
import { readFileSync } from 'node:fs';

test('Korean and English provide the same nonempty translation keys', () => {
  const read = (lang: string) => JSON.parse(readFileSync(`src/i18n/locales/${lang}.json`, 'utf8'));
  const ko = read('ko'), en = read('en');
  assert.deepEqual(Object.keys(ko).sort(), Object.keys(en).sort());
  for (const dictionary of [ko, en]) for (const value of Object.values(dictionary)) {
    assert.equal(typeof value, 'string');
    assert.ok((value as string).trim());
  }
});
