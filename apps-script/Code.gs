/**
 * FlowForge relay (Google Apps Script Web App)
 * - GET  ?action=list                       -> returns jobs as JSON (for dashboard)
 * - POST {action:"create", ...}             -> appends QUEUED row and dispatches GitHub Actions
 * - POST {action:"regenerate", job_id:...}  -> re-queues an existing row and dispatches
 * - POST {action:"updateStatus", ...}       -> updates row (called by Actions)
 *
 * Script Properties required:
 *   GH_TOKEN, GH_REPO (owner/repo), WEBHOOK_SECRET
 * Optional: SHEET_NAME (default "jobs"), GH_WORKFLOW (default "generate.yml")
 */

const PROP = PropertiesService.getScriptProperties();
const SHEET_NAME = PROP.getProperty('SHEET_NAME') || 'jobs';

function sheet_() {
  return SpreadsheetApp.getActive().getSheetByName(SHEET_NAME);
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function doGet(e) {
  const action = (e && e.parameter && e.parameter.action) || 'list';
  if (action === 'list') return json_({ok:true, jobs: listJobs_()});
  return json_({ok:false, error:'unknown action'});
}

function doPost(e) {
  let body = {};
  try { body = JSON.parse(e.postData.contents || '{}'); } catch (err) { return json_({ok:false, error:'bad json'}); }
  const action = body.action;
  if (action === 'create') return json_(createJob_(body));
  if (action === 'regenerate') return json_(regenerateJob_(body));
  if (action === 'updateStatus') return json_(updateStatus_(body));
  return json_({ok:false, error:'unknown action'});
}

function listJobs_() {
  const sh = sheet_();
  const values = sh.getDataRange().getValues();
  if (values.length < 2) return [];
  const headers = values[0].map(String);
  return values.slice(1).filter(r => r[0]).map(r => {
    const o = {}; headers.forEach((h,i) => o[h] = r[i]); return o;
  }).reverse(); // newest first
}

function createJob_(body) {
  const sh = sheet_();
  const headers = sh.getRange(1,1,1,sh.getLastColumn()).getValues()[0].map(String);
  const id = 'job_' + Date.now();
  const row = {
    id: id,
    created_at: new Date().toISOString(),
    prompt: body.prompt || '',
    title: body.title || (body.prompt || '').slice(0,95),
    model: body.model || 'veo-lite',
    aspect: body.aspect || '16:9',
    duration: body.duration || '8',
    privacy: body.privacy || 'private',
    status: 'QUEUED',
    youtube_url: '',
    log_url: '',
    error: '',
    credits_est: body.credits_est || ''
  };
  const arr = headers.map(h => row[h] !== undefined ? row[h] : '');
  sh.appendRow(arr);
  const dispatch = dispatchGithub_(row);
  return {ok:true, job: row, dispatch: dispatch};
}

function regenerateJob_(body) {
  const sh = sheet_();
  const values = sh.getDataRange().getValues();
  const headers = values[0].map(String);
  const idCol = headers.indexOf('id');
  for (let i=1; i<values.length; i++) {
    if (String(values[i][idCol]) === String(body.job_id)) {
      const row = {};
      headers.forEach((h,idx) => row[h] = values[i][idx]);
      row.status = 'QUEUED'; row.youtube_url=''; row.error=''; row.log_url='';
      if (body.model) row.model = body.model;
      if (body.prompt) row.prompt = body.prompt;
      // write back
      headers.forEach((h,idx) => sh.getRange(i+1, idx+1).setValue(row[h] !== undefined ? row[h] : ''));
      const dispatch = dispatchGithub_(row);
      return {ok:true, job: row, dispatch: dispatch};
    }
  }
  return {ok:false, error:'job not found'};
}

function updateStatus_(body) {
  const secret = PROP.getProperty('WEBHOOK_SECRET') || '';
  if (secret && body.secret !== secret) return {ok:false, error:'unauthorized'};
  const sh = sheet_();
  const values = sh.getDataRange().getValues();
  const headers = values[0].map(String);
  const idCol = headers.indexOf('id');
  for (let i=1; i<values.length; i++) {
    if (String(values[i][idCol]) === String(body.job_id)) {
      const set = (col, val) => { const idx = headers.indexOf(col); if (idx>=0 && val !== undefined && val !== '') sh.getRange(i+1, idx+1).setValue(val); };
      set('status', body.status);
      set('youtube_url', body.youtube_url);
      set('log_url', body.log_url);
      set('error', body.error);
      return {ok:true};
    }
  }
  return {ok:false, error:'job not found'};
}

function dispatchGithub_(row) {
  const token = PROP.getProperty('GH_TOKEN');
  const repo = PROP.getProperty('GH_REPO'); // owner/repo
  const workflow = PROP.getProperty('GH_WORKFLOW') || 'generate.yml';
  if (!token || !repo) return {skipped:true, reason:'GH_TOKEN/GH_REPO not set'};
  const url = 'https://api.github.com/repos/' + repo + '/actions/workflows/' + workflow + '/dispatches';
  const payload = {
    ref: 'main',
    inputs: {
      job_id: String(row.id),
      prompt: String(row.prompt || ''),
      title: String(row.title || (row.prompt||'').slice(0,95)),
      model: String(row.model || 'veo-lite'),
      aspect: String(row.aspect || '16:9'),
      duration: String(row.duration || '8'),
      privacy: String(row.privacy || 'private')
    }
  };
  const res = UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { 'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true
  });
  return {status: res.getResponseCode(), body: res.getContentText().slice(0,200)};
}

// Optional: installable trigger on form submit (if you use a Form instead of dashboard)
function onFormSubmit(e) {
  const named = e && e.namedValues ? e.namedValues : {};
  const prompt = (named['Prompt'] || named['prompt'] || [''])[0];
  const title = (named['Title'] || named['title'] || [''])[0];
  const model = (named['Model'] || named['model'] || ['veo-lite'])[0];
  const privacy = (named['Privacy'] || named['privacy'] || ['private'])[0];
  createJob_({prompt: prompt, title: title, model: model, privacy: privacy});
}
