// Classic script. Chỉ truyền danh tính tới đúng cửa sổ và origin đã tải SDK.
(() => {
    if (window.QSChat) return;
    const origin = new URL(document.currentScript.src).origin;
    const demo = location.origin === origin && location.pathname === '/demo'
        && document.currentScript.hasAttribute('data-qs-demo');
    const phone = matchMedia('(max-width: 600px)');
    let frame, auth, timer, finish, loading, closing;
    let generation = 0;
    let opened = false;
    let ready = false;

    function resize() {
        if (!frame) return;
        const full = opened && phone.matches;
        Object.assign(frame.style, {
            width: full ? '100%' : opened ? '370px' : '88px',
            height: full ? '100dvh' : opened ? 'min(560px, 100dvh - 48px)' : '110px',
            bottom: full ? '0' : opened ? '24px' : '0',
            right: full ? '0' : opened ? '24px' : '0',
            borderRadius: opened && !full ? '20px' : '0',
            boxShadow: opened && !full ? '0 18px 55px #172b4d33' : 'none',
        });
    }

    function sendAuth() {
        frame.contentWindow.postMessage({ type: 'qs-chat:auth', ...auth }, origin);
    }

    function destroy() {
        clearTimeout(timer);
        finish?.(false);
        finish = undefined;
        frame?.remove();
        frame = auth = undefined;
        ready = opened = false;
    }

    window.addEventListener('message', (event) => {
        if (!frame || closing || event.origin !== origin || event.source !== frame.contentWindow) return;
        const { type, open } = event.data || {};
        if (type === 'qs-chat:frame-ready') {
            ready = true;
            sendAuth();
        } else if (ready && type === 'qs-chat:state' && typeof open === 'boolean') {
            clearTimeout(timer);
            opened = open;
            resize();
            frame.hidden = false;
            finish?.(true);
            finish = undefined;
        }
    });
    phone.addEventListener('change', resize);

    function clearSession() {
        if (closing) return closing;
        if (!frame) return;
        const current = frame;
        current.hidden = true;
        if (!ready) { destroy(); return; }
        const cleared = new Promise((resolve) => {
            const done = (ok) => {
                window.removeEventListener('message', listener);
                clearTimeout(timeout);
                if (!ok) window.dispatchEvent(new CustomEvent('qs-chat:error', { detail: 'logout_failed' }));
                resolve();
            };
            const listener = (event) => {
                if (event.origin !== origin || event.source !== current.contentWindow) return;
                if (event.data?.type === 'qs-chat:cleared') done(true);
                if (event.data?.type === 'qs-chat:logout-error') done(false);
            };
            const timeout = setTimeout(() => done(false), 3000);
            window.addEventListener('message', listener);
        });
        current.contentWindow.postMessage({ type: 'qs-chat:logout' }, origin);
        closing = cleared.then(() => {
            destroy();
            closing = undefined;
        });
        return closing;
    }

    async function logout() {
        generation++;
        await clearSession();
    }

    async function init({ channel = 'crm', user_id, token, lang = 'vi' } = {}) {
        const current = ++generation;
        if (channel !== 'crm' || typeof user_id !== 'string' || !user_id.trim() || user_id.length > 128
            || typeof token !== 'string' || !token.trim() || token.length > 4096) {
            await clearSession();
            throw new Error('invalid_crm_auth');
        }
        if (closing || (auth && auth.user_id !== user_id)) await clearSession();
        if (current !== generation) return false;
        auth = { user_id, token, lang: lang === 'en' ? 'en' : 'vi' };
        if (frame && ready) sendAuth();
        if (frame) return loading;
        frame = document.createElement('iframe');
        frame.title = 'QS Chat';
        frame.hidden = true;
        frame.referrerPolicy = 'no-referrer';
        frame.style.cssText = 'position:fixed;z-index:2147483000;border:0;max-width:100%;color-scheme:normal';
        frame.src = origin + (demo ? '/demo' : '') + '/qs-chat/frame.html?parent=' + encodeURIComponent(location.origin);
        loading = new Promise((resolve) => { finish = resolve; });
        timer = setTimeout(() => {
            destroy();
            window.dispatchEvent(new CustomEvent('qs-chat:error', { detail: 'frame_unavailable' }));
        }, 12000);
        (document.body || document.documentElement).append(frame);
        return loading;
    }
    window.QSChat = Object.freeze({ init, updateAuth: init, logout });
    window.dispatchEvent(new Event('qs-chat:ready'));
})();
