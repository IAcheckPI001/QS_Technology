import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash, randomBytes, scryptSync } from 'node:crypto';
import { createWorkspaceServer } from '../src/workspaceDev.js';

const origin = 'https://dev-ai.qstechnology.me';
const auth = '/workspace/api/workspace/auth/';
const credentials = { email: 'sample', password: 'test:pass' };
const digest = createHash('sha256').update('Basic ' + Buffer.from('sample:test:pass').toString('base64')).digest('hex');

async function setup(t, account) {
    let time = 0;
    const server = createWorkspaceServer(digest, () => time, account);
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    t.after(() => server.close());
    const base = 'http://127.0.0.1:' + server.address().port;
    const call = (path, headers = {}, method = 'GET', body) => fetch(base + path, {
        method, headers: { origin, 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body),
    });
    const login = (body = credentials, headers) => call(auth + 'login', headers, 'POST', body);
    return { call, login, advance: ms => { time += ms; } };
}

function session(response) {
    assert.equal(response.status, 200);
    const [cookie, csrf] = response.headers.getSetCookie();
    assert.match(cookie, /Path=\/workspace\/api; HttpOnly; Secure; SameSite=Strict/);
    return { cookie: cookie.split(';')[0], 'X-CSRF-Token': csrf.split(';')[0].split('=')[1] };
}

test('optional DEV tester and demo keep separate identities across requests', async t => {
    const salt = randomBytes(16);
    const key = scryptSync('test-only', salt, 32);
    const { call, login } = await setup(t, ['tester', salt.toString('hex'), key.toString('hex')].join(':'));
    const demo = session(await login());
    assert.equal((await login({ email: 'tester', password: credentials.password })).status, 401);
    const tester = session(await login({ email: 'tester', password: 'test-only' }));
    const me = await (await call(auth + 'me', tester)).json();
    assert.equal(me.user.email, 'tester');
    assert.equal(me.user.role, 'tester');
    assert.equal((await (await call(auth + 'me', demo)).json()).user.id, 'dev-workspace');
    assert.throws(() => createWorkspaceServer(digest, Date.now, 'bad-config'));
});

test('DEV login guards reads, flow tests and logout without a browser challenge', async t => {
    const { call, login } = await setup(t);
    assert.throws(() => createWorkspaceServer(''));
    const anon = await call(auth + 'me');
    assert.equal(anon.status, 401);
    assert.equal(anon.headers.has('www-authenticate'), false);
    assert.equal((await call('/check')).status, 401);
    assert.equal((await login(credentials, { origin: 'https://other.example' })).status, 403);
    assert.equal((await login({ email: 'sample:test', password: 'pass' })).status, 401);
    const headers = session(await login());
    const me = await (await call(auth + 'me', headers)).json();
    assert.deepEqual(me.user.permissions, ['conversations:read', 'flows:test']);
    assert.equal((await call('/check', headers)).status, 204);
    assert.equal((await call('/check-write', { cookie: headers.cookie })).status, 403);
    assert.equal((await call('/check-write', headers)).status, 204);
    assert.equal((await call(auth + 'logout', { cookie: headers.cookie }, 'POST')).status, 403);
    assert.equal((await call(auth + 'logout', headers, 'POST')).status, 204);
    assert.equal((await call('/check', headers)).status, 401);
});

test('DEV login limits failures, rotates sessions and expires idle cookies', async t => {
    const { call, login, advance } = await setup(t);
    for (let i = 0; i < 5; i++) assert.equal((await login({})).status, 401);
    assert.equal((await login()).status, 429);
    advance(900_000);
    const first = session(await login());
    const next = session(await login(credentials, first));
    assert.equal((await call('/check', first)).status, 401);
    advance(8 * 3600_000);
    assert.equal((await call('/check', next)).status, 401);
});
