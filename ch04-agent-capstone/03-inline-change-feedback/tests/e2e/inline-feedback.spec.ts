import {test, expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {labels, openChat} from './helpers';

const api = 'http://127.0.0.1:8765/api';

test('AGEXT-07 confirms a new line and separately confirms applying the follow-up', async ({page}, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await openChat(page, locale);
  async function post(path: string, data: object) {
    const res = await page.request.post(api + path, {data});
    expect(res.ok()).toBeTruthy();
    return res.json();
  }
  const {path} = await (await page.request.get(api + '/workspace/fixture-folder')).json();
  const before = readFileSync(path + '/app.py');
  const {id: project_id} = await post('/projects', {name: 'Inline feedback', folder: path});
  const {id: review_id} = await post('/projects/' + project_id + '/review', {});
  const {id: snapshot_id} = await post('/projects/' + project_id + '/snapshots',
    {review_id, paths: ['app.py'], request_id: crypto.randomUUID()});
  const {id: cid} = await post('/conversations', {project_id});
  await post('/selection', {project_id, conversation_id: cid});
  await page.reload();

  const start = (prompt: string) => post('/conversations/' + cid + '/runs',
    {prompt, snapshot_id, request_id: crypto.randomUUID(), coding_task: true});
  const reviews = page.getByRole('button', {name: t.patchReview, exact: true});
  const dialog = page.getByRole('dialog');
  const beforeLine = () => dialog.getByRole('button', {name: new RegExp(t.feedbackAdd + ' app.py ' + t.feedbackNew)}).last();

  await start('Produce a verified fixture patch.');
  await expect(reviews).toHaveCount(1);
  await reviews.first().click();
  await beforeLine().click();
  await dialog.getByRole('textbox', {name: t.feedbackComment}).fill('Preserve the greeting and adjust the selected line.');
  await dialog.getByRole('button', {name: t.feedbackSave, exact: true}).click();
  await expect(dialog).toContainText('Preserve the greeting');
  await dialog.getByRole('button', {name: t.close, exact: true}).click();

  await start('Produce a newer patch from the same snapshot.');
  await expect(reviews).toHaveCount(2);
  await page.reload();
  await reviews.last().click();
  await expect(dialog).toContainText(t.feedbackStale);
  await expect(dialog.getByRole('button', {name: t.feedbackFollowup, exact: true})).toHaveCount(0);
  await dialog.getByText(t.feedbackStale, {exact: true}).scrollIntoViewIfNeeded();
  await dialog.screenshot({path: info.outputPath('stale.png')});
  await dialog.getByRole('button', {name: t.feedbackReanchor, exact: true}).click();
  await beforeLine().click();
  await dialog.getByRole('button', {name: t.feedbackConfirm, exact: true}).click();
  await dialog.getByRole('button', {name: t.feedbackFollowup, exact: true}).click();
  await dialog.getByRole('textbox', {name: t.feedbackPrompt}).fill('Make the requested follow-up.');
  const submitRoute = '**/feedback/submit';
  let posts = 0;
  await page.route(submitRoute, async route => {
    if (route.request().method() !== 'POST') return route.continue();
    posts++;
    const response = await route.fetch();
    expect(response.status()).toBe(202);
    await route.abort();
  });
  await dialog.getByRole('button', {name: t.feedbackSend, exact: true}).click();
  await expect(dialog).toContainText(t.feedbackConnection);
  await expect(reviews).toHaveCount(3);
  await page.reload();
  await reviews.nth(1).click();
  await expect(dialog).toContainText(t.feedbackAccepted);
  expect(posts).toBe(1);
  await page.unroute(submitRoute);
  await dialog.getByRole('button', {name: t.close, exact: true}).click();

  await expect(reviews).toHaveCount(3);
  await reviews.last().click();
  await dialog.getByRole('button', {name: t.patchCheck, exact: true}).click();
  await dialog.getByRole('button', {name: t.patchApply, exact: true}).click();
  const confirm = page.getByRole('dialog', {name: t.patchConfirm});
  await confirm.screenshot({path: info.outputPath('apply-confirm.png')});
  await confirm.getByRole('button', {name: t.cancel, exact: true}).click();
  expect(readFileSync(path + '/app.py')).toEqual(before);
  await dialog.getByRole('button', {name: t.patchApply, exact: true}).click();
  await confirm.getByRole('button', {name: t.patchApply, exact: true}).click();
  await expect(dialog).toContainText(t.patchState_applied);
  expect(readFileSync(path + '/app.py', 'utf8')).toContain('# Inline feedback fixture change');
  const snapshot = await (await page.request.get(api + '/conversations/' + cid)).json();
  expect(snapshot.runs).toHaveLength(3);
  expect(snapshot.runs[2].inline_feedback.revision).toBe(2);
  await dialog.getByRole('button', {name: t.patchRestore, exact: true}).click();
  await confirm.getByRole('button', {name: t.patchRestore, exact: true}).click();
  await expect(dialog).toContainText(t.patchState_rolled_back);
  expect(readFileSync(path + '/app.py')).toEqual(before);
});
