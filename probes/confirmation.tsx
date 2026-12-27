import { createRoot } from 'react-dom/client';
import './styles/globals.css';
import { I18nProvider } from './i18n';
import { WorkspaceFileDownloadFrame } from './components/artifacts/WorkspaceFileDownloadBar';

let id, listener;
const bytes = new TextEncoder().encode('Quarterly earnings\n');
const payload = btoa(String.fromCharCode(...bytes));
window.framesSent = [];
window.dialogs = [];
window.respond = (state, fields={}) => listener(new MessageEvent('message', {
  data: JSON.stringify({v:1,id,state,...fields}),
}));
window.qwenAndroidDownloadV1 = {
  addEventListener(_, fn) { listener = fn; },
  removeEventListener(_, fn) { if (fn === listener) listener = null; },
  postMessage(frame) {
    if (typeof frame === 'string') {
      const cmd = JSON.parse(frame);
      if (cmd.op === 'begin') {
        id = cmd.id;
        window.dialogs.push(cmd);
        window.respond('ready');
      } else if (cmd.op === 'finish' && id === cmd.id) {
        window.respond('choosing');
        window.waitingForChoice = true;
      }
    } else {
      const data = new Uint8Array(frame).slice(36);
      window.framesSent.push(btoa(String.fromCharCode(...data)));
      window.respond('chunk', {offset:data.byteLength});
    }
  },
};
const actions = {
  stat:async()=>({ type:'file', sizeBytes:bytes.length, modifiedMs:1 }),
  readFileBytes:async()=>({offset:0,sizeBytes:bytes.length,returnedBytes:bytes.length,contentBase64:payload}),
};
createRoot(document.getElementById('root')).render(
  <div data-web-shell-root="" data-web-shell-shadcn="" className={location.search.includes('dark')?'dark':''}
    style={{height:165, background:'var(--background)', color:'var(--foreground)'}}>
    <I18nProvider language="en">
      <WorkspaceFileDownloadFrame workspaceActions={actions} workspacePath="reports/summary.md" mimeType="text/markdown">
        <pre style={{padding:14}}>Quarterly earnings</pre>
      </WorkspaceFileDownloadFrame>
    </I18nProvider>
  </div>
);
