const repo = new URLSearchParams(location.search).get("repo");
const text = (id, value) => { document.getElementById(id).textContent = value; };
const start = document.getElementById("start");
function row(label, value) {
  const k = document.createElement("dt");
  const v = document.createElement("dd");
  k.textContent = label;
  v.textContent = value;
  document.getElementById("details").append(k, v);
}
function native(message) {
  return new Promise((resolve, reject) => {
    chrome.runtime.sendNativeMessage("io.quarantine.review", message, result => {
      if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message));
      else if (result?.error) reject(new Error(result.error));
      else resolve(result);
    });
  });
}
async function review() {
  if (!/^[A-Za-z0-9-]{1,39}\/[A-Za-z0-9_.-]{1,100}$/.test(repo)) throw new Error("Invalid repository");
  text("repo", repo);
  text("fallback", "Terminal command: quarantine try https://github.com/" + repo);
  const {plan} = await native({op: "plan", repo});
  row("Commit", plan.commit);
  row("Runtime", [plan.runtime, ...plan.framework_hints].join(" / "));
  row("Startup", plan.startup.join(" "));
  row("Preparation", plan.install);
  row("Wheel acquisition", plan.artifacts.length + " verified downloads");
  row("Build / runtime network", plan.policy.build_network + " / " + plan.policy.network);
  row("Source and scratch", plan.policy.filesystem + " · " + plan.policy.scratch_mib + " MiB temporary");
  row("Host credentials", "Denied");
  row("Limits", plan.policy.memory_mib + " MiB · " + plan.policy.pids + " PIDs · " + plan.policy.seconds + " s");
  row("Preview", plan.preview_port ?? "Disabled");
  if (plan.blockers.length) {
    text("status", plan.blockers.join(". "));
    return;
  }
  text("status", "Ready for terminal approval. Rootless containers share your kernel.");
  start.hidden = false;
  start.addEventListener("click", async event => {
    if (!event.isTrusted) return;
    start.disabled = true;
    try {
      await native({op: "terminal", repo, commit: plan.commit});
      text("status", "Review the exact permissions in the terminal window.");
    } catch (error) {
      text("status", error.message);
    } finally {
      start.disabled = false;
    }
  });
}
review().catch(error => text("status", "Review unavailable. " + error.message));
