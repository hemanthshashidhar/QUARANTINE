chrome.runtime.onMessage.addListener((message, sender) => {
  if (sender.id !== chrome.runtime.id || sender.frameId !== 0 || !sender.tab ||
      !message || Object.keys(message).length !== 1 || message.op !== "review") return;
  const url = new URL(sender.url);
  const match = /^\/([A-Za-z0-9-]{1,39})\/([A-Za-z0-9_.-]{1,100})\/?$/.exec(url.pathname);
  if (url.origin !== "https://github.com" || !match) return;
  const review = new URL(chrome.runtime.getURL("review.html"));
  review.searchParams.set("repo", match[1] + "/" + match[2]);
  chrome.tabs.create({url: review.href});
});
