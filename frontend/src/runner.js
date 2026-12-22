// Generated code only reaches an opaque-origin worker after the user clicks Run.
export function runJS(source) {
  return new Promise((resolve) => {
    const frame = document.createElement("iframe");
    frame.hidden = true;
    frame.sandbox = "allow-scripts";
    const channel = new MessageChannel();
    const timer = setTimeout(() => finish("Stopped · 3 second limit"), 3000);
    function finish(message) {
      clearTimeout(timer);
      channel.port1.close();
      frame.remove();
      resolve(message);
    }
    channel.port1.onmessage = (e) => finish(String(e.data).slice(0, 6000));
    frame.onload = () =>
      frame.contentWindow.postMessage(source, "*", [channel.port2]);
    frame.srcdoc = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; worker-src blob:; connect-src 'none'">
<script>
onmessage = event => {
 const port = event.ports[0];
 const header = [
   "const output=[];",
   "console.log=(...xs)=>{if(output.length<50)output.push(xs.map(String).join(' ').slice(0,300))};",
   "console.assert=(ok,msg)=>{if(!ok)throw Error(msg||'Assertion failed')};"
 ].join("\\n");
 const blob = new Blob([header,"\\n", event.data,"\\n;postMessage(output.join('\\\\n')||'Completed without output');"],{type:"text/javascript"});
 const url = URL.createObjectURL(blob);
 const worker = new Worker(url);
 const stop = text => {worker.terminate(); URL.revokeObjectURL(url); port.postMessage(String(text).slice(0,6000))};
 worker.onerror = err => stop(err.message||"Script failed");
 worker.onmessage = e => stop(e.data);
 setTimeout(()=>stop("Stopped · 3 second limit"),2800);
};
</script>`;
    document.body.append(frame);
  });
}
