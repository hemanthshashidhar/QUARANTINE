(() => {
  const route = /^\/[A-Za-z0-9-]{1,39}\/[A-Za-z0-9_.-]{1,100}\/?$/;
  const tag = document.createElement("quarantine-local-review");
  const shadow = tag.attachShadow({mode: "closed"});
  const style = document.createElement("style");
  style.textContent = ":host{all:initial;position:fixed;right:20px;bottom:20px;z-index:2147483600}button{background:#171c18;color:#c5efa8;border:1px solid #839b79;border-radius:5px;padding:11px 15px;font:600 13px system-ui;letter-spacing:.07em;cursor:pointer}button:focus-visible{outline:3px solid white}";
  const button = document.createElement("button");
  button.textContent = "TRY LOCALLY";
  button.title = "Review this repository with QUARANTINE";
  shadow.append(style, button);
  const reconcile = () => {
    if (route.test(location.pathname) && !tag.isConnected) document.body.append(tag);
    if (!route.test(location.pathname)) tag.remove();
  };
  button.addEventListener("click", event => {
    if (event.isTrusted && route.test(location.pathname)) {
      chrome.runtime.sendMessage({op: "review"});
    }
  });
  reconcile();
  document.addEventListener("turbo:load", reconcile);
  addEventListener("popstate", reconcile);
  setInterval(reconcile, 1500);
})();
