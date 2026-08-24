const $ = (selector) => document.querySelector(selector);
let datasetId = null;

const escapeHtml = (value) => String(value).replace(/[&<>"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[char]);

function profileMarkup(data) {
  const columns = data.columns.map((column) => `<li><strong>${escapeHtml(column.name)}</strong> · ${column.type}${column.pii_flag ? " · <em>PII 提示</em>" : ""}</li>`).join("");
  return `<p><strong>${escapeHtml(data.file_name)}</strong> · ${data.row_count} 行</p><ul class="columns">${columns}</ul>${data.warnings.map((warning) => `<p class="warning">${escapeHtml(warning)}</p>`).join("")}`;
}

async function chooseDataset(data) {
  datasetId = data.id;
  $("#dataset-name").textContent = `当前数据集：${data.file_name}`;
  $("#profile").innerHTML = profileMarkup(data);
}

async function loadDemo() {
  const response = await fetch("/api/datasets");
  const datasets = await response.json();
  await chooseDataset(datasets[0]);
}

async function upload(file) {
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = "";
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  const response = await fetch("/api/datasets", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ file_name: file.name, content_base64: btoa(binary) }) });
  if (!response.ok) throw new Error((await response.json()).detail || "上传失败");
  await chooseDataset(await response.json());
}

function chartMarkup(points) {
  const maximum = Math.max(...points.map((point) => point.value), 1);
  return `<div class="chart">${points.map((point) => `<div class="bar-row"><span>${escapeHtml(point.label)}</span><div class="bar"><i style="width:${Math.max(3, point.value / maximum * 100)}%"></i></div><strong>${point.value.toLocaleString()}</strong></div>`).join("")}</div>`;
}

function tableMarkup(rows) {
  if (!rows.length) return "<p>没有结果。</p>";
  const keys = Object.keys(rows[0]);
  return `<table><thead><tr>${keys.map((key) => `<th>${escapeHtml(key)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${keys.map((key) => `<td>${escapeHtml(row[key])}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

async function ask() {
  if (!datasetId) return;
  const button = $("#ask"); button.disabled = true; $("#status").textContent = "正在生成计划、验证 SQL 并执行只读查询…";
  try {
    const response = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ dataset_id: datasetId, question: $("#question").value }) });
    if (!response.ok) throw new Error((await response.json()).detail || "分析失败");
    const data = await response.json();
    $("#status").innerHTML = `<p class="summary">${escapeHtml(data.summary)}</p>`;
    $("#result").innerHTML = `<section class="panel"><h2>结构化分析计划</h2><p>${escapeHtml(data.plan.rationale)}</p><code>${escapeHtml(data.sql)}</code><h2>结果</h2>${chartMarkup(data.chart)}${tableMarkup(data.rows)}<h2>安全约束</h2><ul>${data.safety.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></section>`;
  } catch (error) { $("#status").textContent = `无法完成分析：${error.message}`; }
  finally { button.disabled = false; }
}

$("#file").addEventListener("change", async (event) => { if (event.target.files[0]) { try { await upload(event.target.files[0]); } catch (error) { $("#status").textContent = error.message; } } });
document.querySelectorAll("[data-question]").forEach((button) => button.addEventListener("click", () => { $("#question").value = button.dataset.question; }));
$("#ask").addEventListener("click", ask);
loadDemo();
