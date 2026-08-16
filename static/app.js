// app.js — dashboard interactivity: bulk send queue, per-lead send/delete, reset confirm

function getComposeValues() {
  return {
    subject: document.getElementById("email-subject").value,
    template: document.getElementById("html-template").value,
  };
}

function logLine(text) {
  const log = document.getElementById("send-log");
  log.textContent = text;
}

async function sendToLead(leadId) {
  const { subject, template } = getComposeValues();
  const resp = await fetch(`/api/send/${leadId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subject, template }),
  });
  const data = await resp.json();
  return data;
}

function updateRowAfterSend(leadId, ok) {
  const row = document.querySelector(`tr[data-lead-id="${leadId}"]`);
  if (row && ok) {
    row.querySelector(".contacted-cell").textContent = "Yes";
  }
}

// ---- Send to a single lead via the row's "Send" button -------------------
document.addEventListener("click", async (e) => {
  if (e.target.matches(".send-one-btn")) {
    const btn = e.target;
    const leadId = btn.dataset.leadId;
    const email = btn.closest("tr").querySelector("td:nth-child(3)").textContent;
    btn.disabled = true;
    logLine(`Sending email to ${email}...`);
    const result = await sendToLead(leadId);
    logLine(result.message);
    updateRowAfterSend(leadId, result.ok);
    btn.disabled = false;
  }

  if (e.target.matches(".delete-btn")) {
    const btn = e.target;
    const leadId = btn.dataset.leadId;
    if (!confirm("Delete this lead?")) return;
    const resp = await fetch(`/api/delete/${leadId}`, { method: "POST" });
    const data = await resp.json();
    if (data.ok) {
      btn.closest("tr").remove();
    }
  }
});

// ---- Send Bulk Email: queue every uncontacted lead, one at a time --------
const bulkBtn = document.getElementById("send-bulk-btn");
if (bulkBtn) {
  bulkBtn.addEventListener("click", async () => {
    bulkBtn.disabled = true;
    const idsResp = await fetch("/api/uncontacted-ids");
    const { ids } = await idsResp.json();

    if (ids.length === 0) {
      logLine("No uncontacted leads to send to.");
      bulkBtn.disabled = false;
      return;
    }

    for (const leadId of ids) {
      const row = document.querySelector(`tr[data-lead-id="${leadId}"]`);
      const email = row ? row.querySelector("td:nth-child(3)").textContent : `lead #${leadId}`;
      logLine(`Sending email to ${email}...`);
      const result = await sendToLead(leadId);
      updateRowAfterSend(leadId, result.ok);
      logLine(result.message);
      // brief pause so the log is readable and to avoid hammering SMTP
      await new Promise((res) => setTimeout(res, 600));
    }

    logLine("Bulk send complete.");
    bulkBtn.disabled = false;
  });
}

// ---- Reset Database, with confirmation ------------------------------------
const resetBtn = document.getElementById("reset-db-btn");
if (resetBtn) {
  resetBtn.addEventListener("click", () => {
    if (confirm("This will permanently delete all leads and send history. Continue?")) {
      document.getElementById("reset-db-form").submit();
    }
  });
}
