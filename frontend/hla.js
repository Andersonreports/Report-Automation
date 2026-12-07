


const API = ""; 

const REPORT_TEMPLATES = [
  { name: "With CL", report_type: "single_hla" },
  { name: "With CL with Photo", report_type: "single_hla_photo" },
  { name: "RPL", report_type: "rpl_couple" },
  { name: "Couple Analysis", report_type: "couple_analysis" },
  { name: "Single RPL", report_type: "single_rpl" },
  { name: "Single Locus", report_type: "single_locus" },
  { name: "HLA-C", report_type: "hla_c" },
  { name: "HLA Typing High Resolution (Transplant Donor)", report_type: "transplant_donor" },
  { name: "HLA (NGS with Photo)", report_type: "ngs_photo" },
  { name: "HLA Typing High Resolution (11 Loci)", report_type: "loci11" },
  { name: "HLA Typing High Resolution (11 Loci with Photo)", report_type: "loci11_photo" },
  { name: "HLA Typing High Resolution (11 Loci with Photo - New Template)", report_type: "loci11_photo_v2" },
  { name: "CDC", report_type: "cdc_crossmatch" },
  { name: "DSA", report_type: "dsa_crossmatch" },
  { name: "DSA Fertility", report_type: "dsa_fertility" },
  { name: "SAB Class I", report_type: "sab_class1" },
  { name: "SAB Class II", report_type: "sab_class2" },
  { name: "Flow", report_type: "flow_crossmatch" },
  { name: "HLA Typing (Luminex)", report_type: "luminex_typing" },
  { name: "Single Luminex", report_type: "single_luminex" },
  { name: "KIR Genotyping", report_type: "kir_genotyping" },
  { name: "KIR Genotyping (New Template)", report_type: "kir_genotyping_v2" },
  { name: "PRA Class I", report_type: "pra_class1" },
  { name: "PRA Class II", report_type: "pra_class2" },
  { name: "Mixed PRA", report_type: "mixed_pra" },
];
const TEMPLATE_TO_RTYPE = {};
REPORT_TEMPLATES.forEach(t => TEMPLATE_TO_RTYPE[t.name] = t.report_type);
const RTYPE_TO_TEMPLATE_NAME = {};
REPORT_TEMPLATES.forEach(t => RTYPE_TO_TEMPLATE_NAME[t.report_type] = t.name);



const RTYPE_COLORS = {
  single_hla:        "#1f497d",
  single_hla_photo:  "#3f6da3",
  rpl_couple:         "#8e44ad",
  couple_analysis:    "#5b4fc4",
  single_rpl:         "#9b59b6",
  single_locus:       "#16a085",
  hla_c:              "#2c6baa",
  transplant_donor:   "#c0392b",
  ngs_photo:          "#d35400",
  loci11:             "#e67e22",
  loci11_photo:       "#ca6f1e",
  loci11_photo_v2:    "#b9770e",
  cdc_crossmatch:     "#2980b9",
  dsa_crossmatch:     "#2471a3",
  dsa_fertility:      "#c2185b",
  sab_class1:         "#27ae60",
  sab_class2:         "#1e8449",
  flow_crossmatch:    "#117a65",
  luminex_typing:     "#b7950b",
  single_luminex:     "#af7ac5",
  kir_genotyping:     "#7d3c98",
  kir_genotyping_v2:  "#1c4f9c",
  pra_class1:         "#a04000",
  pra_class2:         "#ba4a00",
  mixed_pra:          "#935116",
};
function rtypeColor(rtype) { return RTYPE_COLORS[rtype] || "#7f8c8d"; }

// Couple layouts (patient + spouse) that share the RPL reference fields.
const COUPLE_RTYPES = ["rpl_couple", "couple_analysis"];
function isCoupleRtype(rtype) { return COUPLE_RTYPES.includes(rtype); }
function isRplRtype(rtype) { return isCoupleRtype(rtype) || rtype === "single_rpl"; }

// KIR layouts: the classic report and the new card template share one form.
const KIR_RTYPES = ["kir_genotyping", "kir_genotyping_v2"];
function isKirRtype(rtype) { return KIR_RTYPES.includes(rtype); }
const KIR_CEN_OPTS = ["Auto", "Cen-AA", "Cen-AB", "Cen-BB"];
const KIR_TEL_OPTS = ["Auto", "Tel-AA", "Tel-AB", "Tel-BB"];

const HLA_LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1", "DRB3", "DPA1", "DQA1"];
const HLA_LOCUS_LABELS = { DRB3: "DRB3/4/5" };
// Single Luminex's fixed-5-locus typing table (serological/low resolution,
// e.g. "03:XX") never grows the way the NGS reports' 9-locus grid does, so
// its allele card only offers these fields -- entering DPB1/DRB3/DQA1/DPA1
// here would silently be dropped by the PDF builder.
const SINGLE_LUMINEX_LOCI = ["A", "B", "C", "DRB1", "DQB1"];


const SEPARATE_DRB_RTYPES = ["ngs_photo", "transplant_donor"]; 
function isSeparateDrb(rtype) { return rtype !== "loci11" && rtype !== "loci11_photo" && rtype !== "loci11_photo_v2"; }

const DEFAULT_SIG_COUNTS = {
  single_hla: 3, single_hla_photo: 2, rpl_couple: 2, couple_analysis: 2, single_rpl: 2, single_locus: 2, hla_c: 2,
  transplant_donor: 2, ngs_photo: 2, loci11: 3, loci11_photo: 3, loci11_photo_v2: 2, cdc_crossmatch: 2, dsa_crossmatch: 2, dsa_fertility: 2,
  sab_class1: 2, sab_class2: 2,
  flow_crossmatch: 2, luminex_typing: 2, single_luminex: 2, kir_genotyping: 2, kir_genotyping_v2: 2, pra_class1: 2,
  pra_class2: 2, mixed_pra: 2,
};

const SAB_KIT_NAMES = ["Immucor", "One Lambda"];


const NGS_KITS = {
  gendx:   { label: "GENDx",   imgt_release: "3.64", methodology: "Typing by NGS Surfseq using GENDx Kit" },
  immucor: { label: "IMMUCOR", imgt_release: "3.62", methodology: "Typing by NGS illumina MiniSeq using MIA FORA NGS Kits from IMMUCOR." },
};

function applyCurrentNgsKitRelease(c) {
  const kit = String(c.kit || "").toLowerCase();
  const methodology = String(c.methodology || "").toLowerCase();
  const release = String(c.imgt_release || "").trim();
  if ((kit.includes("immucor") || methodology.includes("immucor") || methodology.includes("mia fora")) &&
      (release === "3.56" || release === "3.56.0")) {
    c.imgt_release = "3.62";
  } else if ((kit.includes("gendx") || methodology.includes("surfseq")) && release === "3.62") {
    c.imgt_release = "3.64";
  }
}

function sabKitId(name) {
  const s = String(name || "").trim().toLowerCase();
  if (s.includes("lambda") || s.includes("kit 2") || s.includes("kit2")) return "kit2";
  return "kit1";
}

const _AUTO_SAB_PRA_RE = /^\s*The SAB % PRA Class (?:I|II) is \d+%\.?\s*$/i;

function sabPraSentence(pctText, sabClass) {
  const m = String(pctText || "").match(/\d+/);
  if (!m) return "";
  const cls = String(sabClass || "").trim().toUpperCase().endsWith("II") ? "II" : "I";
  return `The SAB % PRA Class ${cls} is ${parseInt(m[0], 10)}%.`;
}

function isAutoSabPraText(text) {
  return _AUTO_SAB_PRA_RE.test(String(text || ""));
}

function parseSabAlleleTextLocal(text) {
  const result = [];
  for (const raw of String(text || "").trim().split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    const m = line.match(/^(.*)[,\t]\s*([0-9]+(?:\.[0-9]+)?)\s*$/);
    if (!m) continue;
    const allele = m[1].trim().replace(/,+$/, "").trim();
    if (!allele) continue;
    const mfi = parseInt(parseFloat(m[2]), 10);
    if (Number.isNaN(mfi)) continue;
    result.push([allele, mfi]);
  }
  return result.sort((a, b) => b[1] - a[1]);
}

function applySabPraToRemarksComments(pctText, sabClass, remarksInput, commentsInput) {
  const sentence = sabPraSentence(pctText, sabClass);
  if (!sentence) return;
  if (!remarksInput.value.trim() || isAutoSabPraText(remarksInput.value)) {
    remarksInput.value = sentence;
  }
  if (!commentsInput.value.trim() || isAutoSabPraText(commentsInput.value)) {
    commentsInput.value = sentence;
  }
}

const DEFAULT_SIGNATORIES = [
  { name: "Ms. S Aruna Devi", title: "Team Lead – Transplant Immunogenetics<br/>(Reviewed By)" },
  { name: "Nikhala Shree S, Ph.D", title: "Molecular Biologist" },
  { name: "Dr. B. Rayvathy", title: "Consultant Microbiologist" },
];


const state = {
  rtype: "single_hla",
  withLogo: true,
  withSheetLink: true,
  manualCase: null,
  manualDonors: [],
  previewTimer: null,
  bulkCases: [],
  bulkSelected: new Set(),
  bulkCurrentIndex: -1,
  bulkPhotoBytes: {},
  savedPatient: null,
  crossmatchStash: null,
  settings: { signatories: DEFAULT_SIGNATORIES, sig_counts: { ...DEFAULT_SIG_COUNTS }, with_logo: true, nabl: true, signature_stamp: false },
};


const _pdfTokens = {};
const _dirHandles = {};

function renderPdfToCanvas(arrayBuffer, host, token, tokenKey) {
  const lib = window['pdfjs-dist/build/pdf'];
  if (!lib) {
    if (host.dataset.blobUrl) URL.revokeObjectURL(host.dataset.blobUrl);
    const u = URL.createObjectURL(new Blob([arrayBuffer], { type: "application/pdf" }));
    host.dataset.blobUrl = u;
    host.innerHTML = `<iframe src="${u}#toolbar=0&navpanes=0" style="width:100%;flex:1;border:none;min-height:400px;"></iframe>`;
    return Promise.resolve();
  }
  return lib.getDocument({ data: arrayBuffer }).promise.then(doc => {
    if (_pdfTokens[tokenKey] !== token) return;
    host.innerHTML = "";
    const containerW = Math.max((host.clientWidth || 440) - 24, 240);
    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    let chain = Promise.resolve();
    for (let n = 1; n <= doc.numPages; n++) {
      const num = n;
      chain = chain.then(() => {
        if (_pdfTokens[tokenKey] !== token) return;
        return doc.getPage(num).then(page => {
          if (_pdfTokens[tokenKey] !== token) return;
          const vp = page.getViewport({ scale: 1 });
          const cssScale = Math.max(0.4, containerW / vp.width);
          const svp = page.getViewport({ scale: cssScale * dpr });
          const canvas = document.createElement("canvas");
          canvas.className = "preview-page-canvas";
          canvas.width = svp.width;
          canvas.height = svp.height;
          host.appendChild(canvas);
          return page.render({ canvasContext: canvas.getContext("2d"), viewport: svp }).promise;
        });
      });
    }
    return chain;
  });
}

function praResultFor(pct) {
  const v = parseFloat(String(pct || "").replace("%", "").trim());
  if (isNaN(v)) return "";
  if (v < 4) return "Negative";
  if (v <= 10) return "Weak Positive";
  if (v <= 50) return "Moderate Positive";
  return "Strong Positive";
}

function showToast(msg, type = "") {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.className = "toast show" + (type ? " " + type : "");
  setTimeout(() => t.classList.remove("show"), 2800);
}

// Build a readable Error from a failed upload response. Proxies such as nginx
// answer with a full HTML error page rather than our JSON {detail: ...}, so
// dumping the raw body puts markup in front of the user.
async function uploadError(r, fileInput) {
  if (r.status === 413) {
    const f = fileInput && fileInput.files && fileInput.files[0];
    const mb = f ? ` (${(f.size / 1048576).toFixed(1)} MB)` : "";
    return new Error(
      `Too large for the server to accept${mb}. The request was rejected by the web server ` +
      "before it reached the report generator. Ask IT to raise the upload limit" +
      (f ? ", or re-save the workbook without embedded images/extra sheets to shrink it." : ", or process fewer cases at a time.")
    );
  }
  const body = (await r.text()).trim();
  try {
    const detail = JSON.parse(body).detail;
    if (detail) return new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  } catch (_) { }
  if (/^\s*<(!doctype|html)/i.test(body)) {
    return new Error(`Server returned an error page (HTTP ${r.status} ${r.statusText || ""}).`.trim());
  }
  return new Error(body || `Request failed (HTTP ${r.status}).`);
}

function el(tag, attrs = {}, children = []) {
  const e = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => {
    if (k === "class") e.className = v;
    else if (k === "html") e.innerHTML = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  });
  (Array.isArray(children) ? children : [children]).forEach(c => {
    if (c == null) return;
    e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  });
  return e;
}

async function apiPost(path, body) {
  const r = await fetch(API + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw await uploadError(r);
  return r.json();
}
async function apiGet(path) {
  const r = await fetch(API + path);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

function emptyHla() {
  const o = {};
  HLA_LOCI.forEach(l => o[l] = ["", ""]);
  return o;
}

function emptyPerson(extra = {}) {
  return {
    name: "", gender_age: "", hospital_mr_no: "NA", diagnosis: "", referred_by: "",
    hospital_clinic: "", pin: "", sample_number: "", specimen: "Blood - EDTA",
    collection_date: "", receipt_date: "", report_date: "", remarks: "",
    hla: emptyHla(), hla_c_type: "", relationship: "", match: "", ...extra,
  };
}




document.querySelectorAll(".tab").forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById("tab-" + tab.dataset.tab).classList.add("active");
  });
});




function capturePatientForRestore() {
  try {
    const c = collectManualCase();
    if (c && c.patient) {
      const hla = {};
      Object.entries(manualHlaFields).forEach(([locus, pair]) => {
        hla[locus] = [pair[0] ? pair[0].value : "", pair[1] ? pair[1].value : ""];
      });
      state.savedPatient = { ...c.patient, _hla: hla };
    }
    if (CROSSMATCH_RTYPES.includes(state.rtype)) {
      const xf = manualSpecialFields.crossmatch;
      const stash = state.crossmatchStash || { donor: {} };
      if (xf && xf.donor) {
        Object.entries(xf.donor).forEach(([k, input]) => {
          const v = input ? input.value : "";
          if (v && v.trim()) stash.donor[k] = v;
        });
        if (xf.donorPhoto) stash.donorPhoto = xf.donorPhoto;
      }
      if (c.cdc_results) stash.cdc_results = c.cdc_results;
      if (c.dsa_results) stash.dsa_results = c.dsa_results;
      if (c.flow_results) stash.flow_results = c.flow_results;
      state.crossmatchStash = stash;
    }
  } catch (e) {
    state.savedPatient = null;
  }
}

function restorePatientAfterRender() {
  const p = state.savedPatient;
  if (!p) return;
  function set(input, value) { if (input && value != null && String(value).trim()) input.value = value; }
  const g_a = p.gender_age || [p.gender, p.age].filter(Boolean).join(" / ");

  
  set(manualFields.patient_name, p.name);
  set(manualFields.gender_age, g_a);
  set(manualFields.pin, p.pin);
  set(manualFields.sample_number, p.sample_number);
  set(manualFields.hospital_clinic, p.hospital_clinic);
  if (p.specimen && p.specimen !== "Blood - EDTA") set(manualFields.specimen, p.specimen);
  set(manualFields.collection_date, p.collection_date);
  set(manualFields.receipt_date, p.receipt_date);
  set(manualFields.report_date, p.report_date);
  set(manualFields.remarks, p.remarks);
  set(manualFields.gsheet_url, p.gsheet_url);
  if (p.hospital_mr_no && p.hospital_mr_no !== "NA") set(manualFields.hospital_mr_no, p.hospital_mr_no);
  set(manualFields.diagnosis, p.diagnosis);
  set(manualFields.referred_by, p.referred_by);

  
  if (p._hla) {
    Object.entries(p._hla).forEach(([locus, [a1, a2]]) => {
      if (manualHlaFields[locus]) { set(manualHlaFields[locus][0], a1); set(manualHlaFields[locus][1], a2); }
    });
  }

  
  const pra = manualSpecialFields.pra && manualSpecialFields.pra.patient;
  if (pra) {
    set(pra.patient_name, p.name);
    set(pra.gender, p.gender || (g_a.includes("/") ? g_a.split("/")[0].trim() : g_a));
    set(pra.age, p.age || (g_a.includes("/") ? (g_a.split("/")[1] || "").trim() : ""));
    set(pra.pin, p.pin); set(pra.sample_number, p.sample_number);
    set(pra.hospital_clinic, p.hospital_clinic); set(pra.specimen, p.specimen);
    set(pra.collection_date, p.collection_date); set(pra.receipt_date, p.receipt_date);
    set(pra.report_date, p.report_date);
  }

  
  const xp = manualSpecialFields.crossmatch && manualSpecialFields.crossmatch.patient;
  if (xp) {
    set(xp.name, p.name); set(xp.gender_age, g_a); set(xp.pin, p.pin);
    set(xp.sample_number, p.sample_number); set(xp.hospital_clinic, p.hospital_clinic);
    set(xp.collection_date, p.collection_date); set(xp.receipt_date, p.receipt_date);
    set(xp.report_date, p.report_date);
  }


  if (CROSSMATCH_RTYPES.includes(state.rtype) && state.crossmatchStash) {
    const stash = state.crossmatchStash;
    const xm = manualSpecialFields.crossmatch;
    if (xm && xm.donor && stash.donor) {
      Object.entries(stash.donor).forEach(([k, v]) => { if (xm.donor[k]) set(xm.donor[k], v); });
      if (stash.donorPhoto && !xm.donorPhoto) xm.donorPhoto = stash.donorPhoto;
    }
    if (state.rtype === "cdc_crossmatch" && manualSpecialFields.cdc_results && stash.cdc_results) {
      const r = manualSpecialFields.cdc_results, src = stash.cdc_results;
      if (r.t_cell) r.t_cell.value = src.t_cell || "Negative";
      if (r.b_cell) r.b_cell.value = src.b_cell || "Negative";
      set(r.t_with_dtt, src.t_with_dtt); set(r.b_with_dtt, src.b_with_dtt);
    } else if (state.rtype === "dsa_fertility" && manualSpecialFields.dsa_results && stash.dsa_results) {
      fillDsaFertilityResultFields(manualSpecialFields.dsa_results, stash.dsa_results);
    } else if (state.rtype === "dsa_crossmatch" && manualSpecialFields.dsa_results && stash.dsa_results) {
      const r = manualSpecialFields.dsa_results, src = stash.dsa_results;
      set(r.class1_result, src.class1_result); set(r.class1_mfi, src.class1_mfi); set(r.class1_cutoff, src.class1_cutoff);
      set(r.class2_result, src.class2_result); set(r.class2_mfi, src.class2_mfi); set(r.class2_cutoff, src.class2_cutoff);
    } else if (state.rtype === "flow_crossmatch" && manualSpecialFields.flow_results && stash.flow_results) {
      const r = manualSpecialFields.flow_results, src = stash.flow_results;
      set(r.t_mcs, src.t_mcs); set(r.t_interpretation, src.t_interpretation);
      set(r.b_mcs, src.b_mcs); set(r.b_interpretation, src.b_interpretation);
      set(r.interpretation, src.interpretation);
      _flowTLastAutoInterp = src.t_interpretation || "";
      _flowBLastAutoInterp = src.b_interpretation || "";
    }
  }

  
  ["sab", "luminex", "kir"].forEach(key => {
    const sp = manualSpecialFields[key] && manualSpecialFields[key].patient;
    if (!sp) return;
    set(sp.patient_name, p.name); set(sp.gender_age, g_a); set(sp.pin, p.pin);
    set(sp.sample_number, p.sample_number); set(sp.hospital_clinic, p.hospital_clinic);
    set(sp.collection_date, p.collection_date); set(sp.receipt_date, p.receipt_date);
    set(sp.report_date, p.report_date);
  });
}




function initTemplateSelect() {
  const sel = document.getElementById("templateSelect");
  REPORT_TEMPLATES.forEach(t => {
    sel.appendChild(el("option", { value: t.name }, t.name));
  });
  sel.addEventListener("change", () => {
    const newRtype = TEMPLATE_TO_RTYPE[sel.value];
    const activeTab = document.querySelector(".tab.active")?.dataset.tab;
    const bulkCase = state.bulkCases[state.bulkCurrentIndex];
    if (activeTab === "bulk" && bulkCase) {
      
      bulkCase.report_type = newRtype;
      renderBulkList();
      renderBulkEditor(state.bulkCurrentIndex);
      previewBulkCase(state.bulkCurrentIndex);
    } else {
      capturePatientForRestore();
      state.rtype = newRtype;
      renderManualForm();
      restorePatientAfterRender();
      const isRpl = isRplRtype(newRtype);
      const slWrap = document.getElementById("sheetLinkChkWrap");
      if (slWrap) slWrap.style.display = isRpl ? "" : "none";
    }
  });
  // Start from what the dropdown actually shows (browsers can restore a
  // previous choice on refresh), and keep the hidden bulk checkbox in step.
  const _logoSel = document.getElementById("logoSelect");
  state.withLogo = _logoSel.value === "true";
  const _bulkLogoInit = document.getElementById("bulkLogoChk");
  if (_bulkLogoInit) _bulkLogoInit.checked = state.withLogo;
  _logoSel.addEventListener("change", e => {
    state.withLogo = e.target.value === "true";

    const bulkChk = document.getElementById("bulkLogoChk");
    if (bulkChk) bulkChk.checked = state.withLogo;
    if (document.querySelector(".tab[data-tab='bulk']")?.classList.contains("active") && state.bulkCurrentIndex >= 0) {
      previewBulkCase(state.bulkCurrentIndex);
    } else {
      scheduleManualPreview();
    }
  });
  document.getElementById("globalNablChk").addEventListener("change", scheduleManualPreview);
  document.getElementById("globalStampChk").addEventListener("change", scheduleManualPreview);
  document.getElementById("globalSheetLinkChk").addEventListener("change", e => {
    state.withSheetLink = e.target.checked;
    scheduleManualPreview();
  });
}




const PAT_FIELDS = [
  ["patient_name", "Patient Name *", ""],
  ["gender_age", "Gender / Age", ""],
  ["hospital_mr_no", "Hospital MR No.", "NA"],
  ["diagnosis", "Diagnosis", ""],
  ["referred_by", "Referred By", ""],
  ["hospital_clinic", "Hospital / Clinic", ""],
  ["pin", "PIN *", ""],
  ["sample_number", "Sample Number", ""],
  ["specimen", "Specimen", "Blood - EDTA"],
  ["collection_date", "Collection Date (DD-MM-YYYY)", ""],
  ["receipt_date", "Sample Receipt Date (DD-MM-YYYY)", ""],
  ["report_date", "Report Date (DD-MM-YYYY)", ""],
  ["remarks", "Remarks", ""],
  ["gsheet_url", "Allele Details URL (Google Sheet link, optional)", ""],
];
const PAT_FULL_WIDTH_KEYS = new Set(["remarks", "gsheet_url"]);



const HLA_C_SPECIMEN_OPTIONS = ["Peripheral Blood", "EDTA Blood", "DNA (POC)"];

function buildPatientInfoCard(prefix, fieldsRef, rtype) {
  const card = el("div", { class: "card" }, [
    el("h3", {}, [el("i", { class: "fas fa-user" }), " Patient Information"]),
  ]);
  const grid = el("div", { class: "field-grid" });
  PAT_FIELDS.forEach(([key, label, def]) => {
    const isHlaCSpecimen = rtype === "hla_c" && key === "specimen";
    const input = isHlaCSpecimen
      ? el("select", { id: `${prefix}_${key}`, onchange: scheduleManualPreview },
          HLA_C_SPECIMEN_OPTIONS.map(o => el("option", { value: o }, o)))
      : el("input", { type: "text", id: `${prefix}_${key}`, value: def, oninput: scheduleManualPreview });
    if (isHlaCSpecimen) input.value = HLA_C_SPECIMEN_OPTIONS[0];
    fieldsRef[key] = input;
    const isRplOnly = key === "gsheet_url";
    const isRpl = isRplRtype(rtype);
    const wrap = el("div", { class: "field" + (PAT_FULL_WIDTH_KEYS.has(key) ? " full" : ""), style: (isRplOnly && !isRpl) ? "display:none" : "" }, [
      el("label", {}, label),
      input,
    ]);
    grid.appendChild(wrap);
  });
  card.appendChild(grid);
  return card;
}

function buildHlaAlleleCard(prefix, hlaFieldsRef, separateDrb = false, lociList = HLA_LOCI) {
  const card = el("div", { class: "card" }, [
    el("h3", {}, [el("i", { class: "fas fa-dna" }), " HLA Results"]),
  ]);
  const grid = el("div", { class: "allele-grid" });
  grid.appendChild(el("div", { class: "allele-row" }, [
    el("span", {}, ""), el("span", { style: "font-size:10px;font-weight:700;color:var(--text-muted);" }, "ALLELE 1"),
    el("span", { style: "font-size:10px;font-weight:700;color:var(--text-muted);" }, "ALLELE 2"),
  ]));
  function addRow(locus, label) {
    const a1 = el("input", { type: "text", placeholder: "e.g. A*02:01:01", id: `${prefix}_${locus}_1`, oninput: scheduleManualPreview });
    const a2 = el("input", { type: "text", placeholder: "Allele 2", id: `${prefix}_${locus}_2`, oninput: scheduleManualPreview });
    hlaFieldsRef[locus] = [a1, a2];
    grid.appendChild(el("div", { class: "allele-row" }, [el("span", { class: "locus-lbl" }, label), a1, a2]));
  }
  lociList.forEach(locus => {
    if (locus === "DRB3" && separateDrb) {
      addRow("DRB3", "DRB3");
      addRow("DRB4", "DRB4");
      addRow("DRB5", "DRB5");
    } else {
      addRow(locus, HLA_LOCUS_LABELS[locus] || locus);
    }
  });
  card.appendChild(grid);
  return card;
}

function buildDonorCard(prefix, fieldsRef, hlaFieldsRef, title = "Donor Information", separateDrb = false) {
  const card = el("div", { class: "card" }, [
    el("h3", {}, [el("i", { class: "fas fa-user-friends" }), " " + title]),
  ]);
  const grid = el("div", { class: "field-grid" });
  const DONOR_FIELDS = [
    ["name", "Donor Name", ""], ["gender_age", "Gender / Age", ""],
    ["relationship", "Relationship", ""], ["hospital_mr_no", "Hospital MR No.", "NA"],
    ["diagnosis", "Diagnosis", ""], ["referred_by", "Referred By", ""],
    ["hospital_clinic", "Hospital / Clinic", ""], ["pin", "PIN", "NA"],
    ["sample_number", "Sample Number", "NA"], ["specimen", "Specimen", "Blood - EDTA"],
    ["collection_date", "Collection Date", ""], ["receipt_date", "Sample Receipt Date", ""],
    ["report_date", "Report Date", ""], ["match", "Match (e.g. '6 of 12 at High Resolution')", ""],
    ["remarks", "Remarks", ""],
  ];
  DONOR_FIELDS.forEach(([key, label, def]) => {
    const input = el("input", { type: "text", value: def, oninput: scheduleManualPreview });
    fieldsRef[key] = input;
    grid.appendChild(el("div", { class: "field" }, [el("label", {}, label), input]));
  });
  card.appendChild(grid);
  const hlaCard = buildHlaAlleleCard(prefix + "_donor", hlaFieldsRef, separateDrb);
  card.appendChild(hlaCard.querySelector(".allele-grid"));
  return card;
}

async function browseOutputFolder(inputEl, btnEl) {
  const originalHtml = btnEl.innerHTML;
  btnEl.disabled = true;
  btnEl.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Waiting…';
  try {
    // Native OS folder dialog runs server-side and gives back a real absolute
    // path (unlike the browser's File System Access API, which only exposes
    // the bare folder name) — try it first, same headroom as the backend's
    // subprocess timeout instead of aborting early.
    let backendError = null;
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 125000);
      try {
        const r = await fetch(API + "/open-folder-dialog", { signal: ctrl.signal });
        const d = await r.json();
        if (d.path) { inputEl.value = d.path; delete _dirHandles[inputEl.id]; return; }
        if (d.error) throw new Error(d.error);
        if (r.ok) return; // user cancelled the native dialog
        throw new Error("HTTP " + r.status);
      } finally {
        clearTimeout(timer);
      }
    } catch (e) { backendError = e && e.message; }

    if (window.showDirectoryPicker) {
      try {
        const handle = await window.showDirectoryPicker({ mode: "readwrite" });
        _dirHandles[inputEl.id] = handle;
        inputEl.value = handle.name;
        showToast(`Output folder set: ${handle.name}`, "success");
      } catch (e) {
        if (e.name !== "AbortError") showToast("Could not open folder picker: " + e.message, "error");
      }
      return;
    }

    showToast("Could not open the folder dialog" + (backendError ? " (" + backendError + ")" : "") + ". Type the path manually.", "error");
    inputEl.focus();
  } finally {
    btnEl.disabled = false;
    btnEl.innerHTML = originalHtml;
  }
}

function buildGenBar(onGenerate) {
  const outputInput = el("input", { type: "text", id: "manualOutputInput", placeholder: "Output folder (leave blank for default backend/reports-hla)", style: "flex:1; padding:7px 10px; border:1px solid var(--input-border); border-radius:6px; font-size:11px;" });
  const browseBtn = el("button", { class: "btn-folder-sm" }, [el("i", { class: "fas fa-folder-open" }), " Browse"]);
  browseBtn.addEventListener("click", () => browseOutputFolder(outputInput, browseBtn));
  const row1 = el("div", { class: "gen-bar" }, [
    outputInput,
    browseBtn,
    el("button", { class: "btn-sm btn-primary", onclick: onGenerate }, [el("i", { class: "fas fa-file-pdf" }), " Generate Report"]),
  ]);
  const pdfDraftInput = el("input", { type: "file", accept: ".pdf", class: "hidden" });
  pdfDraftInput.addEventListener("change", () => {
    if (pdfDraftInput.files.length) loadDraftFromPdf(pdfDraftInput.files[0]);
    pdfDraftInput.value = "";
  });
  const row2 = el("div", { class: "gen-bar" }, [
    el("button", { class: "btn-sm btn-outline", onclick: () => saveDraft("manual") }, [el("i", { class: "fas fa-save" }), " Save Draft"]),
    el("button", { class: "btn-sm btn-outline", onclick: () => loadDraft("manual") }, [el("i", { class: "fas fa-folder-open" }), " Load Draft"]),
    el("button", {
      class: "btn-sm btn-outline", title: "A returning patient no longer listed in Find Patients? Upload their previous report PDF to pull their details back in.",
      onclick: () => pdfDraftInput.click(),
    }, [el("i", { class: "fas fa-file-pdf" }), " Load from PDF"]),
    pdfDraftInput,
    el("button", {
      class: "btn-sm btn-danger-outline", onclick: () => {
        renderManualForm();
        const sabStatus = document.getElementById("bulkSabImportStatus");
        if (sabStatus) sabStatus.textContent = "";
      }
    }, [el("i", { class: "fas fa-eraser" }), " Clear Form"]),
  ]);
  return el("div", {}, [row1, row2]);
}


let manualFields = {};
let manualHlaFields = {};
let manualDonorFields = [];
let manualDonorHlaFields = [];
let manualDonorPhotoBytes = [];   
let manualPatientPhoto = { bytes: null };
let manualSpecialFields = {};
let manualDonorsListEl = null;    
let _ngsPhotoLastAutoInterp = ""; 

function _getNgsPhotoAutoInterp() {
  const pName = (manualFields.patient_name?.value || "").trim() || "—";
  if (!manualDonorFields.length) {
    return `The Patient (${pName}) had showed about — match with the Donor (—).`;
  }
  return manualDonorFields.map(df => {
    const dName = (df.name?.value || "").trim() || "—";
    let match = (df.match?.value || "").trim().replace(/\s*\(\d+%\)/, "").trim() || "—";
    return `The Patient (${pName}) had showed about ${match} match with the Donor (${dName}).`;
  }).join("\n");
}

function _getNgsPhotoCaseAutoInterp(c) {
  const pName = (c.patient?.name || "").trim() || "—";
  const donors = c.donors || [];
  if (!donors.length) {
    return `The Patient (${pName}) had showed about — match with the Donor (—).`;
  }
  return donors.map(d => {
    const dName = (d.name || "").trim() || "—";
    const match = (d.match || "").trim().replace(/\s*\(\d+%\)/, "").trim() || "—";
    return `The Patient (${pName}) had showed about ${match} match with the Donor (${dName}).`;
  }).join("\n");
}

function _isNgsPhotoAutoInterp(value, c) {
  const lines = String(value || "").trim().split(/\n+/).filter(Boolean);
  const donors = c.donors || [];
  const autoLine = /^The Patient \(.+\) had showed about .+ match with the Donor \(.+\)\.$/;
  return lines.length === Math.max(donors.length, 1) && lines.every(line => autoLine.test(line.trim()));
}

function _refreshNgsPhotoInterp() {
  const ta = manualSpecialFields.ngs_photo_interpretation;
  if (!ta) return;
  const auto = _getNgsPhotoAutoInterp();
  if (ta.value === _ngsPhotoLastAutoInterp) {
    ta.value = auto;
    _ngsPhotoLastAutoInterp = auto;
  }
}

let _luminexLastAutoInterp = "";

function _getLuminexAutoInterp() {
  const lx = manualSpecialFields.luminex;
  if (!lx) return "";
  const pName = (lx.patient.patient_name?.value || "").trim() || "—";
  const dName = (lx.donor.name?.value || "").trim() || "—";
  const matchScore = (lx.matchScore?.value || "").trim();
  if (!matchScore) return "";
  return `The Patient (${pName}) had showed about ${matchScore} match with the Donor (${dName}).`;
}

function _refreshLuminexInterp() {
  const lx = manualSpecialFields.luminex;
  if (!lx?.interpretation) return;
  const auto = _getLuminexAutoInterp();
  if (lx.interpretation.value === _luminexLastAutoInterp) {
    lx.interpretation.value = auto;
    _luminexLastAutoInterp = auto;
  }
}

let _flowTLastAutoInterp = "";
let _flowBLastAutoInterp = "";



function _flowInterpFromMcs(raw, lowMax, highMax) {
  const s = String(raw || "").trim();
  const v = parseFloat(s.replace(/[<>=≤≥\s]/g, ""));
  if (isNaN(v)) return null;
  // "<45" means strictly below 45 -> Negative; ">60" means above 60 -> Positive.
  if (/^(<|≤)/.test(s) && v <= lowMax) return "Negative";
  if (/^(>|≥)/.test(s) && v >= highMax) return "Positive";
  if (v < lowMax) return "Negative";
  if (v <= highMax) return "Borderline";
  return "Positive";
}

function _refreshFlowInterp() {
  const r = manualSpecialFields.flow_results;
  if (!r || !r.t_mcs || !r.t_interpretation) return;
  const tAuto = _flowInterpFromMcs(r.t_mcs.value, 45, 60);
  if (tAuto && (r.t_interpretation.value === "" || r.t_interpretation.value === _flowTLastAutoInterp)) {
    r.t_interpretation.value = tAuto;
    _flowTLastAutoInterp = tAuto;
  }
  const bAuto = _flowInterpFromMcs(r.b_mcs.value, 86, 116);
  if (bAuto && (r.b_interpretation.value === "" || r.b_interpretation.value === _flowBLastAutoInterp)) {
    r.b_interpretation.value = bAuto;
    _flowBLastAutoInterp = bAuto;
  }
}

function clearManualRefs() {
  manualFields = {};
  manualHlaFields = {};
  manualDonorFields = [];
  manualDonorHlaFields = [];
  manualDonorPhotoBytes = [];
  manualPatientPhoto = { bytes: null };
  manualSpecialFields = {};
  manualDonorsListEl = null;
}

const SPECIALIZED_RTYPES = [
  "cdc_crossmatch", "dsa_crossmatch", "dsa_fertility", "flow_crossmatch", "luminex_typing",
  "kir_genotyping", "kir_genotyping_v2", "pra_class1", "pra_class2", "mixed_pra",
  "sab_class1", "sab_class2",
];

const CROSSMATCH_RTYPES = ["cdc_crossmatch", "dsa_crossmatch", "dsa_fertility", "flow_crossmatch"];






const MULTI_DONOR_RTYPES = ["transplant_donor", "rpl_couple", "couple_analysis", "ngs_photo", "loci11", "loci11_photo", "loci11_photo_v2"];


const PHOTO_RTYPES = ["ngs_photo", "cdc_crossmatch", "dsa_crossmatch", "flow_crossmatch", "luminex_typing", "loci11_photo", "loci11_photo_v2", "single_luminex", "single_hla_photo"];

function buildPhotoUploadField(label, onChange, existingB64 = null) {
  const fileInput = el("input", { type: "file", accept: "image/png,image/jpeg,image/bmp,image/tiff", class: "hidden" });
  const status = el("span", { style: "font-size:11px; color:var(--text-muted);" },
    existingB64 ? "Photo loaded." : "No photo selected.");
  const btn = el("button", { class: "btn-sm btn-outline", type: "button", onclick: () => fileInput.click() },
    [el("i", { class: "fas fa-camera" }), " Upload Photo"]);
  fileInput.addEventListener("change", () => {
    if (!fileInput.files.length) return;
    const file = fileInput.files[0];
    const reader = new FileReader();
    reader.onload = () => {
      onChange(reader.result.split(",")[1]);
      status.textContent = "Uploaded: " + file.name;
      scheduleManualPreview();
    };
    reader.readAsDataURL(file);
  });
  return el("div", { class: "field" }, [
    el("label", {}, label),
    el("div", { style: "display:flex; align-items:center; gap:10px;" }, [btn, fileInput, status]),
  ]);
}


function buildManualDonorsSection(rtype, col) {
  const sectionTitle = isCoupleRtype(rtype) ? "Spouse / Donor" : "Donor";
  const outerCard = el("div", { class: "card" });
  const hdr = el("div", { style: "display:flex; align-items:center; justify-content:space-between; margin-bottom:8px;" }, [
    el("h3", { style: "margin:0;" }, [el("i", { class: "fas fa-user-friends" }), " Donors"]),
    el("button", {
      class: "btn-sm btn-outline", type: "button",
      onclick: () => addManualDonorCard(rtype, sectionTitle)
    },
      [el("i", { class: "fas fa-plus" }), " Add Donor"]),
  ]);
  outerCard.appendChild(hdr);
  manualDonorsListEl = el("div", {});
  outerCard.appendChild(manualDonorsListEl);
  col.appendChild(outerCard);
  addManualDonorCard(rtype, sectionTitle);
}

function addManualDonorCard(rtype, sectionTitle) {
  const idx = manualDonorFields.length;
  const df = {}, dhf = {}, photoRef = { bytes: null };
  manualDonorFields.push(df);
  manualDonorHlaFields.push(dhf);
  manualDonorPhotoBytes.push(photoRef);
  const separateDrb = isSeparateDrb(rtype);
  const cardTitle = sectionTitle + " " + (idx + 1);

  const card = el("div", { class: "card donor-card", style: "margin-bottom:8px; border:1px solid var(--card-border);" });
  const cardHdr = el("div", { style: "display:flex; align-items:center; justify-content:space-between; margin-bottom:6px;" }, [
    el("h4", { style: "margin:0; font-size:13px;" }, [el("i", { class: "fas fa-user-friends" }), " " + cardTitle]),
  ]);
  const rmBtn = el("button", { class: "btn-sm btn-danger-outline", type: "button" }, [el("i", { class: "fas fa-times" }), " Remove"]);
  rmBtn.addEventListener("click", () => {
    const i = manualDonorFields.indexOf(df);
    if (i >= 0) { manualDonorFields.splice(i, 1); manualDonorHlaFields.splice(i, 1); manualDonorPhotoBytes.splice(i, 1); }
    card.remove();
    renumberManualDonorCards(sectionTitle);
    scheduleManualPreview();
  });
  cardHdr.appendChild(rmBtn);
  card.appendChild(cardHdr);

  const DONOR_FIELDS = [
    ["name", "Donor Name", ""], ["gender_age", "Gender / Age", ""],
    ["relationship", "Relationship", ""], ["hospital_mr_no", "Hospital MR No.", "NA"],
    ["diagnosis", "Diagnosis", ""], ["referred_by", "Referred By", ""],
    ["hospital_clinic", "Hospital / Clinic", ""], ["pin", "PIN", "NA"],
    ["sample_number", "Sample Number", "NA"], ["specimen", "Specimen", "Blood - EDTA"],
    ["collection_date", "Collection Date", ""], ["receipt_date", "Sample Receipt Date", ""],
    ["report_date", "Report Date", ""], ["match", "Match (e.g. '6 of 12 at High Resolution')", ""],
    ["remarks", "Remarks", ""],
  ];
  const grid = el("div", { class: "field-grid" });
  DONOR_FIELDS.forEach(([key, label, def]) => {
    const isRemarks = key === "remarks";
    const input = isRemarks
      ? el("textarea", { oninput: scheduleManualPreview })
      : el("input", { type: "text", value: def, oninput: scheduleManualPreview });
    df[key] = input;
    // Couple Analysis prints these once, from the patient (wife) card.
    if (rtype === "couple_analysis" && COUPLE_SHARED_FIELDS.includes(key)) return;
    grid.appendChild(el("div", { class: "field" + (isRemarks ? " full" : "") }, [el("label", {}, label), input]));
  });
  card.appendChild(grid);

  const hlaWrapper = buildHlaAlleleCard("man_donor" + idx, dhf, separateDrb);
  card.appendChild(hlaWrapper.querySelector(".allele-grid"));

  if (rtype === "ngs_photo" || rtype === "loci11_photo" || rtype === "loci11_photo_v2") {
    card.appendChild(buildPhotoUploadField("Donor Photo", b64 => { photoRef.bytes = b64; }));
  }

  if (manualDonorsListEl) manualDonorsListEl.appendChild(card);
  scheduleManualPreview();
}

function renumberManualDonorCards(sectionTitle) {
  if (!manualDonorsListEl) return;
  manualDonorsListEl.querySelectorAll(".donor-card h4").forEach((h, i) => {
    h.innerHTML = '<i class="fas fa-user-friends"></i> ' + sectionTitle + " " + (i + 1);
  });
}

function renderManualForm() {
  clearManualRefs();
  const col = document.getElementById("manualFormCol");
  col.innerHTML = "";
  const rtype = state.rtype;

  if (!SPECIALIZED_RTYPES.includes(rtype)) {
    col.appendChild(buildPatientInfoCard("man", manualFields, rtype));
  }

  if (rtype === "ngs_photo" || rtype === "loci11_photo" || rtype === "loci11_photo_v2" || rtype === "single_luminex" || rtype === "single_hla_photo") {
    const photoCard = el("div", { class: "card" });
    photoCard.appendChild(el("h3", {}, [el("i", { class: "fas fa-camera" }), " Patient Photo"]));
    photoCard.appendChild(buildPhotoUploadField("Patient Photo", b64 => { manualPatientPhoto.bytes = b64; }));
    col.appendChild(photoCard);
  }

  if (["single_hla", "single_hla_photo", "transplant_donor", "ngs_photo", "loci11", "loci11_photo", "loci11_photo_v2", "rpl_couple", "couple_analysis", "single_rpl"].includes(rtype)) {
    col.appendChild(buildHlaAlleleCard("man_pat", manualHlaFields, isSeparateDrb(rtype)));
  }
  if (rtype === "single_luminex") {
    col.appendChild(buildHlaAlleleCard("man_pat", manualHlaFields, false, SINGLE_LUMINEX_LOCI));
  }

  if (MULTI_DONOR_RTYPES.includes(rtype)) {
    buildManualDonorsSection(rtype, col);
  }

  if (rtype === "ngs_photo") {
    const interpCard = el("div", { class: "card" }, [el("h3", {}, "Interpretation")]);
    const interpInput = el("textarea", { oninput: scheduleManualPreview });
    manualSpecialFields.ngs_photo_interpretation = interpInput;
    _ngsPhotoLastAutoInterp = _getNgsPhotoAutoInterp();
    interpInput.value = _ngsPhotoLastAutoInterp;
    interpCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "INTERPRETATION (OPTIONAL OVERRIDE)"),
      interpInput,
    ]));
    col.appendChild(interpCard);
  }

  if (isRplRtype(rtype)) {
    const rplRefCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-dna" }), rtype === "couple_analysis" ? " Couple HLA Summary" : " RPL Reference"])]);
    const hlaCLabel = isCoupleRtype(rtype) ? "HLA-C Type (Maternal)" : "HLA-C Type (Maternal/Paternal)";
    const hlaCInput = el("input", { type: "text", placeholder: "e.g. C1, C2 (leave blank to auto-detect from HLA-C alleles)", oninput: scheduleManualPreview });
    manualSpecialFields.rpl_hla_c = hlaCInput;
    const rplFieldRows = [
      el("div", { class: "field full" }, [el("label", {}, hlaCLabel), hlaCInput]),
    ];
    if (isCoupleRtype(rtype)) {
      const hlaCDonorInput = el("input", { type: "text", placeholder: "e.g. C1, C2 (leave blank to auto-detect from HLA-C alleles)", oninput: scheduleManualPreview });
      manualSpecialFields.rpl_hla_c_donor = hlaCDonorInput;
      rplFieldRows.push(
        el("div", { class: "field full" }, [el("label", {}, "HLA-C Type (Paternal)"), hlaCDonorInput]),
      );
      const overallPctInput = el("input", { type: "text", placeholder: "Auto-calculated from Match field",
        oninput: () => { overallPctInput.dataset.userEdited = "1"; scheduleManualPreview(); } });
      const class2PctInput = el("input", { type: "text", placeholder: "Auto-calculated from DRB1/DQB1 overlap",
        oninput: () => { class2PctInput.dataset.userEdited = "1"; scheduleManualPreview(); } });
      manualSpecialFields.rpl_match_pct = overallPctInput;
      manualSpecialFields.rpl_class2_pct = class2PctInput;
      rplFieldRows.push(
        el("div", { class: "field" }, [el("label", {}, "Overall Match % (Optional Override)"), overallPctInput]),
        el("div", { class: "field" }, [el("label", {}, "Class-II Match % (Optional Override)"), class2PctInput]),
      );
    }
    rplRefCard.appendChild(el("div", { class: "field-grid" }, rplFieldRows));
    col.appendChild(rplRefCard);
  }

  if (rtype === "single_locus") {
    const card = el("div", { class: "card" }, [el("h3", {}, "Single Locus Result")]);
    const grid = el("div", { class: "field-grid" });
    
    const locusSel = el("select", { onchange: scheduleManualPreview },
      SINGLE_LOCUS_LOCI.map(l => el("option", { value: l }, l)));
    locusSel.value = "C";
    manualSpecialFields.sl_locus = locusSel;
    grid.appendChild(el("div", { class: "field" }, [el("label", {}, "Locus"), locusSel]));
    
    [["Allele 1", "sl_allele1"], ["Allele 2", "sl_allele2"], ["Note (optional)", "sl_note"]].forEach(([lbl, key]) => {
      const input = el("input", { type: "text", oninput: scheduleManualPreview });
      manualSpecialFields[key] = input;
      grid.appendChild(el("div", { class: "field" }, [el("label", {}, lbl), input]));
    });
    card.appendChild(grid);
    col.appendChild(card);
  }

  if (rtype === "hla_c") {
    const card = el("div", { class: "card" }, [el("h3", {}, "HLA-C Result")]);
    const grid = el("div", { class: "field-grid" });
    [["Allele 1", "hc_allele1"], ["Allele 2", "hc_allele2"], ["Remark (Maternal HLA-C Type)", "hc_remark"]].forEach(([lbl, key]) => {
      const input = el("input", { type: "text", oninput: scheduleManualPreview });
      manualSpecialFields[key] = input;
      grid.appendChild(el("div", { class: "field" }, [el("label", {}, lbl), input]));
    });
    card.appendChild(grid);
    col.appendChild(card);
  }

  if (CROSSMATCH_RTYPES.includes(rtype)) {
    buildCrossmatchSection(col, rtype);
  }

  if (rtype === "luminex_typing") {
    buildLuminexSection(col);
  }

  if (isKirRtype(rtype)) {
    buildKirSection(col, rtype);
  }

  if (["pra_class1", "pra_class2", "mixed_pra"].includes(rtype)) {
    buildPraSection(col, rtype);
  }

  if (rtype === "sab_class1" || rtype === "sab_class2") {
    buildSabSection(col, rtype);
  }

  if (["single_hla", "single_hla_photo", "transplant_donor", "ngs_photo", "loci11", "loci11_photo", "loci11_photo_v2", "rpl_couple", "couple_analysis", "single_rpl"].includes(rtype)) {
    const imgtInput = el("input", { type: "text", placeholder: "e.g. 3.56.0", oninput: scheduleManualPreview });
    manualSpecialFields.imgt_release = imgtInput;

    const methCard = el("div", { class: "card" }, [el("h3", {}, "Methodology")]);
    const methTA = el("textarea", {
      placeholder: "Leave blank to use default (MiniSeq or SurfSeq based on NABL setting)",
      style: "resize:vertical; min-height:60px;",
      oninput: scheduleManualPreview
    });
    manualSpecialFields.methodology = methTA;
    methCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "METHODOLOGY (OPTIONAL OVERRIDE)"),
      methTA,
    ]));

    const kitCard = el("div", { class: "card" }, [el("h3", {}, "Kit")]);
    const kitSel = el("select", {}, [
      el("option", { value: "" }, "Select kit to auto-fill IMGT Release + Methodology"),
      ...Object.entries(NGS_KITS).map(([key, k]) => el("option", { value: key }, k.label)),
    ]);
    kitSel.addEventListener("change", () => {
      const preset = NGS_KITS[kitSel.value];
      if (preset) {
        imgtInput.value = preset.imgt_release;
        methTA.value = preset.methodology;
      }
      scheduleManualPreview();
    });
    manualSpecialFields.kit = kitSel;
    kitCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "KIT"),
      kitSel,
    ]));
    col.appendChild(kitCard);

    const imgtCard = el("div", { class: "card" }, [el("h3", {}, "IMGT/HLA Release")]);
    imgtCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "IMGT/HLA RELEASE"),
      imgtInput,
    ]));
    col.appendChild(imgtCard);

    col.appendChild(methCard);

    const statusCard = el("div", { class: "card" }, [el("h3", {}, "Typing Status")]);
    const statusSel = el("select", {}, ["Complete", "Incomplete"].map(o => el("option", { value: o }, o)));
    statusSel.addEventListener("change", scheduleManualPreview);
    manualSpecialFields.typing_status = statusSel;
    statusCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "TYPING STATUS"),
      statusSel,
    ]));
    col.appendChild(statusCard);
  }

  col.appendChild(buildGenBar(generateManual));
  scheduleManualPreview();
}


const _XM_RELATIONS = ["Brother", "Sister", "Father", "Mother", "Son", "Daughter", "Husband", "Wife",
  "Spouse", "Uncle", "Aunt", "Cousin", "Nephew", "Niece", "Grandfather", "Grandmother"];

// Crossmatch donors: "brother" -> "Related as Brother" (suggested while typing, applied on leaving the field).
function _attachRelatedAs(input) {
  let dl = document.getElementById("xm-related-as-list");
  if (!dl) {
    dl = el("datalist", { id: "xm-related-as-list" },
      _XM_RELATIONS.map(r => el("option", { value: "Related as " + r })));
    document.body.appendChild(dl);
  }
  input.setAttribute("list", dl.id);
  input.addEventListener("change", () => {
    const v = input.value.trim();
    if (!v || /^related\s+as\b/i.test(v) || /^(na|n\/a)$/i.test(v)) return;
    const word = v.charAt(0).toUpperCase() + v.slice(1).toLowerCase();
    input.value = "Related as " + word;
    scheduleManualPreview();
  });
}

// ── DSA Fertility (Paternal Antibody) result fields ──────────────────────────
// Manual entry: Result / MFI / Risk Level for Class I and II, plus optional
// Impression / Interpretation overrides (left blank -> generated in the PDF).
// sharedComments: { ta, set } -- the patient card's comments textarea, used as the
// single Comments box (auto-filled from the risk levels, editable).
function buildDsaFertilityResultFields(resGrid, data, onChange, liveBind = false, sharedComments = null) {
  const r = {};
  const sel = (opts, value) => {
    const s = el("select", {}, opts.map(([v, t]) => el("option", { value: v }, t)));
    if (value != null && value !== "") s.value = value;
    return s;
  };
  const RESULT_OPTS = [["Negative", "Negative"], ["Positive", "Positive"]];
  const RISK_OPTS = [["", "-- Select --"], ["I", "I"], ["II", "II"], ["III", "III"], ["IV", "IV"]];
  const add = (key, label, input, full = false) => {
    r[key] = input;
    if (liveBind) {
      const ev = input.tagName === "SELECT" ? "change" : "input";
      input.addEventListener(ev, () => { data[key] = input.value; onChange(); });
    } else {
      input.addEventListener(input.tagName === "SELECT" ? "change" : "input", onChange);
    }
    resGrid.appendChild(el("div", { class: "field" + (full ? " full" : "") }, [el("label", {}, label), input]));
  };
  ["1", "2"].forEach(n => {
    const cls = n === "1" ? "Class I" : "Class II";
    add(`class${n}_result`, `${cls} Result`, sel(RESULT_OPTS, data[`class${n}_result`] || "Negative"));
    add(`class${n}_mfi`, `${cls} MFI Value`, el("input", { type: "text", value: data[`class${n}_mfi`] || "", placeholder: "e.g. 929" }));
    add(`class${n}_risk`, `${cls} Risk Level`, sel(RISK_OPTS, data[`class${n}_risk`] || ""));
  });
  add("report_status", "Report Status", el("input", { type: "text", value: data.report_status || "Final" }));
  const ta = (key, ph) => { const t = el("textarea", { placeholder: ph }); t.value = data[key] || ""; return t; };
  add("impression", "Impression (optional - auto-generated if blank)",
    ta("impression", "Anti-paternal HLA Class I IgG detected \u2014 MFI ..., Risk level ..."), true);
  add("interpretation", "Interpretation (optional - auto-generated if blank)",
    ta("interpretation", "Luminex bead-based screening of the patient's serum against the husband's lymphocytes ..."), true);

  // Comments: filled from the selected risk levels, editable. Once edited by
  // hand it is no longer overwritten (clear it to get the automatic text back).
  let commentsTa;
  if (sharedComments && sharedComments.ta) {
    commentsTa = sharedComments.ta;        // patient card's comments box
    r.comments = commentsTa;
  } else {
    commentsTa = ta("comments", "Filled automatically from the risk levels");
    commentsTa.rows = 4;
    add("comments", "Comments (auto-filled from risk levels - editable)", commentsTa, true);
  }
  const pushComments = () => {
    if (liveBind) data.comments = commentsTa.value;
    if (sharedComments && sharedComments.set) sharedComments.set(commentsTa.value);
  };
  if (commentsTa.value.trim()) commentsTa.dataset.userEdited = "1";
  const regenComments = () => {
    if (commentsTa.dataset.userEdited === "1") return;
    const risks = [r.class1_risk.value, r.class2_risk.value];
    commentsTa.value = ["IV", "III", "II", "I"]
      .filter(lvl => risks.includes(lvl) && DSA_FERT_RISK_COMMENTS[lvl])
      .map(lvl => DSA_FERT_RISK_COMMENTS[lvl]).join("\n");
    pushComments();
  };
  commentsTa.addEventListener("input", () => {
    commentsTa.dataset.userEdited = commentsTa.value.trim() ? "1" : "";
    pushComments();
    if (!commentsTa.value.trim()) regenComments();
    onChange();
  });
  [r.class1_risk, r.class2_risk].forEach(s => s.addEventListener("change", () => { regenComments(); onChange(); }));
  r.regenComments = regenComments;
  regenComments();

  if (liveBind) {
    // make sure defaults shown in the selects are saved on the case too
    Object.entries(r).forEach(([k, inp]) => { if (inp && inp.tagName && data[k] == null) data[k] = inp.value; });
  }
  return r;
}

// Risk-level comment lines (same wording as the report).
const DSA_FERT_RISK_COMMENTS = {
  IV: "*INTERPRETATION- Risk Level-*IV – MFI >5000 – Indicates Transplant veto apart from exceptional cases. Further testing such as CDC tests, or complement fixation in Luminex assays (C1q, C3d or C4d) should be considered in these cases to further refine risk profiles.",
  I: "*INTERPRETATION- Risk Level-*I – MFI < 1000 – Indicates No detectable HLA antibody.",
};

function readDsaFertilityResultFields(r) {
  const out = {};
  ["class1_result", "class1_mfi", "class1_risk", "class2_result", "class2_mfi", "class2_risk",
   "report_status", "impression", "interpretation", "comments"].forEach(k => { out[k] = r[k] ? r[k].value.trim() : ""; });
  out.class1_result = out.class1_result || "Negative";
  out.class2_result = out.class2_result || "Negative";
  out.report_status = out.report_status || "Final";
  return out;
}

function fillDsaFertilityResultFields(r, src) {
  Object.entries(r).forEach(([k, inp]) => {
    if (inp && inp.tagName && src[k] != null && String(src[k]).trim()) inp.value = src[k];
  });
  // saved comments count as hand-edited; otherwise rebuild from the risk levels
  if (r.comments && src.comments && String(src.comments).trim()) r.comments.dataset.userEdited = "1";
  if (r.regenComments) r.regenComments();
}

function buildCrossmatchSection(col, rtype) {
  const patCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-user" }), " Patient (Crossmatch)"])]);
  const patGrid = el("div", { class: "field-grid" });
  const PAT_X_FIELDS = [["name", "Patient Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["diagnosis", "Diagnosis"], ["hospital_clinic", "Hospital/Clinic"],
  ["sample_type", "Sample Type"], ["collection_date", "Collection Date"], ["receipt_date", "Receipt Date"],
  ["report_date", "Report Date"], ["remarks", "Remarks (optional)"], ["comments", "Additional Comments (optional)"]];
  const isFert = rtype === "dsa_fertility";
  if (isFert) {
    PAT_X_FIELDS.splice(1, 0, ["referred_by", "Doctor Name"]);
    PAT_X_FIELDS.forEach(f => { if (f[0] === "sample_number") f[1] = "Sample ID"; });
  }
  const xf = { patient: {}, donor: {}, patientPhoto: null, donorPhoto: null };
  PAT_X_FIELDS.forEach(([k, l]) => {
    // DSA Fertility: the comments box is the report's single Comments section,
    // auto-filled from the risk levels (see buildDsaFertilityResultFields)
    const isFertComments = isFert && k === "comments";
    const input = isFertComments
      ? el("textarea", { rows: "4", oninput: scheduleManualPreview })
      : el("input", { type: "text", oninput: scheduleManualPreview });
    xf.patient[k] = input;
    patGrid.appendChild(el("div", { class: "field" + (isFertComments ? " full" : "") }, [
      el("label", {}, isFertComments ? "Comments (auto-filled from risk levels - editable)" : l), input]));
  });
  patCard.appendChild(patGrid);
  if (!isFert) patCard.appendChild(buildPhotoUploadField("Patient Photo", b64 => { xf.patientPhoto = b64; }));
  col.appendChild(patCard);

  const donCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-user-friends" }),
    isFert ? " Husband / Donor" : " Donor (Crossmatch)"])]);
  const donGrid = el("div", { class: "field-grid" });
  const DON_X_FIELDS = [["name", "Donor Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
    ["sample_number", "Sample Number"], ["relationship", "Relationship"], ["sample_type", "Sample Type"],
    ["collection_date", "Collection Date"], ["receipt_date", "Receipt Date"], ["report_date", "Report Date"],
    ["remarks", "Remarks (optional)"]];
  DON_X_FIELDS.forEach(([k, l]) => {
    const isRemarks = k === "remarks";
    const input = isRemarks
      ? el("textarea", { oninput: scheduleManualPreview })
      : el("input", { type: "text", oninput: scheduleManualPreview });
    if (k === "relationship" && !isFert) _attachRelatedAs(input);
    xf.donor[k] = input;
    donGrid.appendChild(el("div", { class: "field" + (isRemarks ? " full" : "") }, [el("label", {}, l), input]));
  });
  donCard.appendChild(donGrid);
  if (isFert) {
    // Donor Specimen wording on the fertility report
    const stLbl = donGrid.querySelectorAll("label")[DON_X_FIELDS.findIndex(f => f[0] === "sample_type")];
    if (stLbl) stLbl.textContent = "Husband Sample Type";
    if (xf.donor.sample_type && !xf.donor.sample_type.value) xf.donor.sample_type.value = "ACD whole blood";
    if (xf.donor.relationship && !xf.donor.relationship.value) xf.donor.relationship.value = "Husband";
    // default sample type for the wife's sample (editable)
    if (xf.patient.sample_type && !xf.patient.sample_type.value) xf.patient.sample_type.value = "Serum";
  } else {
    donCard.appendChild(buildPhotoUploadField("Donor Photo", b64 => { xf.donorPhoto = b64; }));
  }
  col.appendChild(donCard);

  manualSpecialFields.crossmatch = xf;

  const resCard = el("div", { class: "card" }, [el("h3", {}, "Results")]);
  const resGrid = el("div", { class: "field-grid" });
  if (rtype === "cdc_crossmatch") {
    const r = {};
    [["t_cell", "T-Cell Result"], ["b_cell", "B-Cell Result"]].forEach(([k, l]) => {
      const sel = el("select", { onchange: scheduleManualPreview }, [
        el("option", { value: "Negative" }, "Negative"),
        el("option", { value: "Doubtful" }, "Doubtful"),
        el("option", { value: "Weak Positive" }, "Weak Positive"),
        el("option", { value: "Positive" }, "Positive"),
        el("option", { value: "Strong Positive" }, "Strong Positive"),
      ]);
      r[k] = sel;
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), sel]));
    });
    [["t_with_dtt", "T-Cell Dead Cell %"], ["b_with_dtt", "B-Cell Dead Cell %"]].forEach(([k, l]) => {
      const inp = el("input", { type: "text", placeholder: "<10% Dead cells", oninput: scheduleManualPreview });
      r[k] = inp;
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
    });
    manualSpecialFields.cdc_results = r;
  } else if (rtype === "dsa_crossmatch") {
    const r = {};
    [["class1_result", "Class I Result"], ["class1_mfi", "Class I MFI"], ["class1_cutoff", "Class I Cutoff"],
    ["class2_result", "Class II Result"], ["class2_mfi", "Class II MFI"], ["class2_cutoff", "Class II Cutoff"]].forEach(([k, l]) => {
      const input = el("input", { type: "text", oninput: scheduleManualPreview });
      r[k] = input;
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
    });
    manualSpecialFields.dsa_results = r;
  } else if (rtype === "dsa_fertility") {
    manualSpecialFields.dsa_results = buildDsaFertilityResultFields(resGrid, {}, scheduleManualPreview, false,
      { ta: xf.patient.comments });
  } else if (rtype === "flow_crossmatch") {
    const r = {};
    [["t_mcs", "T-Cells MCS"], ["t_interpretation", "T-Cells Interpretation"],
    ["b_mcs", "B-Cells MCS"], ["b_interpretation", "B-Cells Interpretation"]].forEach(([k, l]) => {
      const input = el("input", { type: "text", oninput: scheduleManualPreview });
      r[k] = input;
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
    });
    const interpInput = el("input", { type: "text", placeholder: "Leave blank to auto-generate from MCS values", oninput: scheduleManualPreview });
    r.interpretation = interpInput;
    resGrid.appendChild(el("div", { class: "field full" }, [el("label", {}, "Interpretation Override (optional)"), interpInput]));
    manualSpecialFields.flow_results = r;
  }
  resCard.appendChild(resGrid);
  col.appendChild(resCard);
}


function buildLuminexSection(col) {
  const patCard = el("div", { class: "card" }, [el("h3", {}, "Patient")]);
  const patGrid = el("div", { class: "field-grid" });
  const lx = { patient: {}, donor: {}, patHla: {}, donHla: {}, patPhoto: null, donPhoto: null };
  [["patient_name", "Patient Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"], ["sample_number", "Sample Number"],
  ["diagnosis", "Diagnosis"], ["hospital_clinic", "Hospital/Clinic"], ["relation", "Relation"],
  ["sample_type", "Sample Type"], ["collection_date", "Collection Date"], ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]
  ].forEach(([k, l]) => {
    const input = el("input", { type: "text", oninput: scheduleManualPreview });
    lx.patient[k] = input;
    patGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
  });
  patCard.appendChild(patGrid);
  patCard.appendChild(buildPhotoUploadField("Patient Photo", b64 => { lx.patPhoto = b64; }));
  col.appendChild(patCard);

  const patHlaCard = buildHlaAlleleCard("lx_pat", lx.patHla);
  col.appendChild(patHlaCard);

  const donCard = el("div", { class: "card" }, [el("h3", {}, "Donor")]);
  const donGrid = el("div", { class: "field-grid" });
  [["name", "Donor Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"], ["sample_number", "Sample Number"],
  ["relation", "Relation"], ["sample_type", "Sample Type"], ["collection_date", "Collection Date"]
  ].forEach(([k, l]) => {
    const input = el("input", { type: "text", oninput: scheduleManualPreview });
    lx.donor[k] = input;
    donGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
  });
  donCard.appendChild(donGrid);
  donCard.appendChild(buildPhotoUploadField("Donor Photo", b64 => { lx.donPhoto = b64; }));
  col.appendChild(donCard);

  const donHlaCard = buildHlaAlleleCard("lx_don", lx.donHla);
  col.appendChild(donHlaCard);

  const interpCard = el("div", { class: "card" }, [el("h3", {}, "Interpretation")]);
  const matchScoreInput = el("input", { type: "text", placeholder: "e.g. 6 of 12 at High Resolution", oninput: scheduleManualPreview });
  lx.matchScore = matchScoreInput;
  const interpInput = el("textarea", { oninput: scheduleManualPreview });
  lx.interpretation = interpInput;
  _luminexLastAutoInterp = "";
  interpCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "MATCH SCORE"), matchScoreInput]),
    el("div", { class: "field full" }, [el("label", {}, "INTERPRETATION"), interpInput]),
  ]));
  col.appendChild(interpCard);

  const lxRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const lxRemarksInput = el("textarea", { oninput: scheduleManualPreview });
  const lxDonorRemarksInput = el("textarea", { oninput: scheduleManualPreview });
  const lxCommentsInput = el("textarea", { oninput: scheduleManualPreview });
  lx.patient.remarks = lxRemarksInput;
  lx.donor.remarks = lxDonorRemarksInput;
  lx.patient.comments = lxCommentsInput;
  lxRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), lxRemarksInput]),
    el("div", { class: "field full" }, [el("label", {}, "Donor Remarks"), lxDonorRemarksInput]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), lxCommentsInput]),
  ]));
  col.appendChild(lxRemCard);

  manualSpecialFields.luminex = lx;
}


const KIR_GENES = ["2DL1","2DL2","2DL3","2DL4","2DL5","2DS1","2DS2","2DS3","2DS4","2DS5","3DL1","3DL2","3DL3","3DS1","2DP1","3DP1"];

function _normalizeKirGeneVal(v) {
  if (v === "Present") return "+";
  if (v === "Absent") return "-";
  return v;
}

// Extra inputs of "KIR Genotyping (New Template)": haplotype overrides,
// clinical implications and methodology. Blank / "Auto" = the report's default.
function _buildKirV2Card(onChange) {
  const opt = o => el("option", { value: o }, o === "Auto" ? "Auto (from marker genes)" : o);
  const inputs = {
    cen: el("select", { onchange: onChange }, KIR_CEN_OPTS.map(opt)),
    tel: el("select", { onchange: onChange }, KIR_TEL_OPTS.map(opt)),
    clinical: el("textarea", { oninput: onChange, placeholder: "One point per line. Leave blank for the standard text for the genotype." }),
    methodology: el("input", { type: "text", oninput: onChange, placeholder: "PCR-SSP (Low Resolution)" }),
  };
  const card = el("div", { class: "card" }, [el("h3", {}, "New Template: Result Summary")]);
  card.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field" }, [el("label", {}, "Centromeric Haplotype"), inputs.cen]),
    el("div", { class: "field" }, [el("label", {}, "Telomeric Haplotype"), inputs.tel]),
    el("div", { class: "field full" }, [el("label", {}, "Methodology"), inputs.methodology]),
    el("div", { class: "field full" }, [el("label", {}, "Clinical Implications"), inputs.clinical]),
  ]));
  return { card, inputs };
}

function _setKirV2Inputs(inputs, c) {
  inputs.cen.value = c.kir_cen_override || "Auto";
  inputs.tel.value = c.kir_tel_override || "Auto";
  inputs.clinical.value = c.kir_clinical || "";
  inputs.methodology.value = c.kir_methodology || "";
}

function buildKirSection(col, rtype) {
  const isV2 = rtype === "kir_genotyping_v2";
  const patCard = el("div", { class: "card" }, [el("h3", {}, "Patient")]);
  const patGrid = el("div", { class: "field-grid" });
  const kir = { patient: {}, genes: {} };
  [["patient_name", "Patient Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"], ["sample_number", "Sample Number"],
  ["hospital_mr_no", "Hospital MR No."], ["specimen", "Specimen"], ["hospital_clinic", "Hospital/Clinic"],
  ...(isV2 ? [["referred_by", "Referring Clinician"]] : []),
  ["collection_date", "Collection Date"], ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]
  ].forEach(([k, l]) => {
    const input = el("input", { type: "text", oninput: scheduleManualPreview });
    kir.patient[k] = input;
    patGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
  });
  patCard.appendChild(patGrid);
  col.appendChild(patCard);

  const geneCard = el("div", { class: "card" }, [el("h3", {}, "KIR Genes (+ / -)")]);
  const geneGrid = el("div", { class: "field-grid cols-3" });
  KIR_GENES.forEach(g => {
    const sel = el("select", { onchange: scheduleManualPreview }, [
      el("option", { value: "-" }, "-"), el("option", { value: "+" }, "+"),
    ]);
    kir.genes[g] = sel;
    geneGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "KIR" + g), sel]));
  });
  geneCard.appendChild(geneGrid);
  col.appendChild(geneCard);

  const gtCard = el("div", { class: "card" }, [el("h3", {}, "Genotype / Interpretation")]);
  const gtSel = el("select", { onchange: scheduleManualPreview }, [
    el("option", { value: "Auto" }, "Auto-calculate"), el("option", { value: "AA" }, "AA"), el("option", { value: "AB" }, "AB"), el("option", { value: "BB" }, "BB"),
  ]);
  kir.genotypeOverride = gtSel;
  const interp = el("textarea", { oninput: scheduleManualPreview });
  kir.interpretation = interp;
  gtCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field" }, [el("label", {}, "Genotype Override"), gtSel]),
    el("div", { class: "field full" }, [el("label", {}, "Interpretation"), interp]),
  ]));
  col.appendChild(gtCard);

  if (isV2) {
    const v2 = _buildKirV2Card(scheduleManualPreview);
    kir.v2 = v2.inputs;
    col.appendChild(v2.card);
  }

  const kirRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const kirRemarksInput = el("textarea", { oninput: scheduleManualPreview });
  const kirCommentsInput = el("textarea", { oninput: scheduleManualPreview });
  kir.patient.remarks = kirRemarksInput;
  kir.patient.comments = kirCommentsInput;
  kirRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), kirRemarksInput]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), kirCommentsInput]),
  ]));
  col.appendChild(kirRemCard);

  manualSpecialFields.kir = kir;
}


function buildPraSection(col, rtype) {
  const patCard = el("div", { class: "card" }, [el("h3", {}, "Patient")]);
  const patGrid = el("div", { class: "field-grid" });
  const pra = { patient: {}, result: {} };
  [["patient_name", "Patient Name"], ["gender", "Gender"], ["age", "Age"], ["specimen", "Specimen"],
  ["hospital_clinic", "Hospital/Clinic"], ["pin", "PIN"], ["sample_number", "Sample Number"],
  ["collection_date", "Collection Date"], ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]
  ].forEach(([k, l]) => {
    const input = el("input", { type: "text", oninput: scheduleManualPreview });
    pra.patient[k] = input;
    patGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
  });
  patCard.appendChild(patGrid);
  col.appendChild(patCard);

  const resCard = el("div", { class: "card" }, [el("h3", {}, "Result")]);
  const resGrid = el("div", { class: "field-grid" });
  if (rtype === "mixed_pra") {
    const pct1 = el("input", { type: "text", placeholder: "e.g. 25" });
    const res1 = el("input", {
      type: "text", readonly: true,
      style: "background:#f1f5f9; color:var(--text-muted); cursor:default;"
    });
    const pct2 = el("input", { type: "text", placeholder: "e.g. 10" });
    const res2 = el("input", {
      type: "text", readonly: true,
      style: "background:#f1f5f9; color:var(--text-muted); cursor:default;"
    });

    function syncResults() {
      res1.value = praResultFor(pct1.value);
      res2.value = praResultFor(pct2.value);
      scheduleManualPreview();
    }
    pct1.addEventListener("input", syncResults);
    pct2.addEventListener("input", syncResults);

    pra.result.pra_percentage_1 = pct1; pra.result.pra_result_1 = res1;
    pra.result.pra_percentage_2 = pct2; pra.result.pra_result_2 = res2;

    [["% PRA Class I", pct1], ["Result Class I", res1],
    ["% PRA Class II", pct2], ["Result Class II", res2]].forEach(([l, inp]) => {
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
    });
  } else {
    [["pra_percentage", "% PRA"], ["pra_result", "Result"]].forEach(([k, l]) => {
      const input = el("input", { type: "text", oninput: scheduleManualPreview });
      pra.result[k] = input;
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), input]));
    });
  }
  resCard.appendChild(resGrid);
  col.appendChild(resCard);

  const praRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const praRemarksInput = el("textarea", { oninput: scheduleManualPreview });
  const praCommentsInput = el("textarea", { oninput: scheduleManualPreview });
  pra.patient.remarks = praRemarksInput;
  pra.patient.comments = praCommentsInput;
  praRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), praRemarksInput]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), praCommentsInput]),
  ]));
  col.appendChild(praRemCard);

  manualSpecialFields.pra = pra;
}


function applySabImportData(sab, data, overwritePatient = true) {
  const fields = data.patient || {};
  Object.entries(fields).forEach(([k, v]) => {
    if (sab.patient[k] && v) {
      if (overwritePatient || !sab.patient[k].value.trim()) sab.patient[k].value = v;
    }
  });
  if (data.alleles && data.alleles.length) {
    sab.alleleTextarea.value = data.alleles.map(([a, m]) => `${a},${m}`).join("\n");
  }
  if (data.chart_bytes) {
    sab.chartBytes = data.chart_bytes;
    sab.chartStatus.textContent = "Chart imported from Excel.";
  }
  if (data.sab_class) {
    sab.classSelect.value = data.sab_class;
  }
  if (data.pra_pct != null) {
    sab.praInput.value = String(data.pra_pct);
  }
  applySabPraToRemarksComments(sab.praInput.value, sab.classSelect.value,
    sab.patient.remarks, sab.patient.comments);
  scheduleManualPreview();
}

function buildSabSection(col, rtype) {
  const sab = { patient: {} };
  manualSpecialFields.sab = sab;

  
  const patCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-user" }), " Patient Information"])]);
  const patGrid = el("div", { class: "field-grid" });
  const SAB_PAT_FIELDS = [
    ["patient_name", "Patient Name *", ""], ["gender_age", "Gender / Age", ""],
    ["hospital_mr_no", "Hospital MR No", "NA"], ["specimen", "Specimen", "Serum"],
    ["hospital_clinic", "Hospital / Clinic", ""], ["pin", "PIN", ""],
    ["sample_number", "Sample Number", ""], ["collection_date", "Sample Collection Date (DD-MM-YYYY)", ""],
    ["receipt_date", "Sample Receipt Date (DD-MM-YYYY)", ""], ["report_date", "Report Date (DD-MM-YYYY)", ""],
  ];
  SAB_PAT_FIELDS.forEach(([key, label, def]) => {
    const input = el("input", { type: "text", value: def, oninput: scheduleManualPreview });
    sab.patient[key] = input;
    patGrid.appendChild(el("div", { class: "field" }, [el("label", {}, label), input]));
  });
  patCard.appendChild(patGrid);
  col.appendChild(patCard);

  
  const classCard = el("div", { class: "card" }, [el("h3", {}, "SAB Class & % PRA")]);
  const classSelect = el("select", {}, [el("option", { value: "I" }, "I"), el("option", { value: "II" }, "II")]);
  classSelect.value = rtype === "sab_class2" ? "II" : "I";
  sab.classSelect = classSelect;
  const praInput = el("input", { type: "text", placeholder: "e.g. 79  -> fills Remarks & Comments" });
  sab.praInput = praInput;
  classCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field" }, [el("label", {}, "SAB Class"), classSelect]),
    el("div", { class: "field" }, [el("label", {}, "% PRA"), praInput]),
  ]));
  col.appendChild(classCard);

  
  const remCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const remarksInput = el("textarea", { oninput: scheduleManualPreview });
  const commentsInput = el("textarea", { oninput: scheduleManualPreview });
  sab.patient.remarks = remarksInput;
  sab.patient.comments = commentsInput;
  remCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), remarksInput]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), commentsInput]),
  ]));
  col.appendChild(remCard);

  const refreshPra = () => {
    applySabPraToRemarksComments(praInput.value, classSelect.value, remarksInput, commentsInput);
    scheduleManualPreview();
  };
  praInput.addEventListener("input", refreshPra);
  classSelect.addEventListener("change", () => {
    const newRtype = classSelect.value === "II" ? "sab_class2" : "sab_class1";
    if (state.rtype !== newRtype) {
      state.rtype = newRtype;
      const templateSelect = document.getElementById("templateSelect");
      if (templateSelect) templateSelect.value = RTYPE_TO_TEMPLATE_NAME[newRtype] || templateSelect.value;
    }
    refreshPra();
  });

  
  const alleleCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-vial" }), " Allele Data (one per line: Allele,MFI)"])]);
  const alleleTextarea = el("textarea", {
    placeholder: "A*01:01,2126\nA*36:01,992\nDQA1*01:01, DQB1*05:01,1755",
    style: "min-height:140px; font-family:'Inter',sans-serif; font-size:12px;",
    oninput: scheduleManualPreview,
  });
  sab.alleleTextarea = alleleTextarea;
  alleleCard.appendChild(el("div", { class: "field full" }, [alleleTextarea]));
  col.appendChild(alleleCard);

  
  const chartCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-chart-bar" }), " Bead Specificity Chart"])]);
  const chartStatus = el("span", { style: "font-size:11px; color:var(--text-muted);" }, "No chart uploaded.");
  sab.chartStatus = chartStatus;
  const chartFileInput = el("input", { type: "file", accept: "image/*", class: "hidden" });
  const chartBtn = el("button", { class: "btn-sm btn-outline", type: "button", onclick: () => chartFileInput.click() },
    [el("i", { class: "fas fa-upload" }), " Upload Chart Image"]);
  chartFileInput.addEventListener("change", () => {
    if (!chartFileInput.files.length) return;
    const file = chartFileInput.files[0];
    const reader = new FileReader();
    reader.onload = () => {
      sab.chartBytes = reader.result.split(",")[1];
      chartStatus.textContent = "Uploaded: " + file.name;
      scheduleManualPreview();
    };
    reader.readAsDataURL(file);
  });
  chartCard.appendChild(el("div", { style: "display:flex; align-items:center; gap:10px;" }, [chartBtn, chartFileInput, chartStatus]));
  col.appendChild(chartCard);
}




function val(input) { return input ? input.value.trim() : ""; }
function checked(input) { return input ? input.checked : false; }

function collectAlleles(hlaFieldsObj) {
  const hla = {};
  Object.entries(hlaFieldsObj).forEach(([locus, [a1, a2]]) => {
    hla[locus] = [val(a1) || null, val(a2) || null];
  });
  return hla;
}

function collectManualCase() {
  const rtype = state.rtype;
  const nabl = checked(document.getElementById("globalNablChk"));
  const stamp = checked(document.getElementById("globalStampChk"));

  let patient, donors = [];

  if (CROSSMATCH_RTYPES.includes(rtype)) {
    const xf = manualSpecialFields.crossmatch || { patient: {}, donor: {} };
    patient = emptyPerson({
      name: val(xf.patient.name), gender_age: val(xf.patient.gender_age), pin: val(xf.patient.pin),
      sample_number: val(xf.patient.sample_number), diagnosis: val(xf.patient.diagnosis) || "NA",
      hospital_clinic: val(xf.patient.hospital_clinic),
      sample_type: val(xf.patient.sample_type) || "Serum",
      referred_by: val(xf.patient.referred_by),
      collection_date: val(xf.patient.collection_date), receipt_date: val(xf.patient.receipt_date),
      report_date: val(xf.patient.report_date), photo_bytes: xf.patientPhoto || null,
      remarks: val(xf.patient.remarks), comments: val(xf.patient.comments),
    });
    const donor = emptyPerson({
      name: val(xf.donor.name), gender_age: val(xf.donor.gender_age), pin: val(xf.donor.pin) || "NA",
      sample_number: val(xf.donor.sample_number) || "NA", relationship: val(xf.donor.relationship),
      sample_type: val(xf.donor.sample_type) || (rtype === "dsa_fertility" ? "ACD whole blood" : "Sodium Heparin Whole Blood"),
      collection_date: val(xf.donor.collection_date), receipt_date: val(xf.donor.receipt_date),
      report_date: val(xf.donor.report_date), photo_bytes: xf.donorPhoto || null,
      remarks: val(xf.donor.remarks),
    });
    donors = [donor];
    const c = { report_type: rtype, nabl, with_logo: state.withLogo, signature_stamp: stamp, include_gsheet_link: state.withSheetLink, patient, donors, rpl_reference: {} };
    if (rtype === "cdc_crossmatch") {
      const r = manualSpecialFields.cdc_results || {};
      c.cdc_results = {
        t_cell: r.t_cell ? r.t_cell.value : "Negative", b_cell: r.b_cell ? r.b_cell.value : "Negative",
        t_with_dtt: val(r.t_with_dtt) || "<10% Dead cells", t_without_dtt: val(r.t_with_dtt) || "<10% Dead cells",
        b_with_dtt: val(r.b_with_dtt) || "<10% Dead cells", b_without_dtt: val(r.b_with_dtt) || "<10% Dead cells",
      };
      
    } else if (rtype === "dsa_crossmatch") {
      const r = manualSpecialFields.dsa_results || {};
      c.dsa_results = {
        class1_result: val(r.class1_result) || "Negative", class1_mfi: val(r.class1_mfi),
        class1_cutoff: val(r.class1_cutoff) || ">1000", class2_result: val(r.class2_result) || "Negative",
        class2_mfi: val(r.class2_mfi), class2_cutoff: val(r.class2_cutoff) || ">1000",
      };
    } else if (rtype === "dsa_fertility") {
      c.dsa_results = readDsaFertilityResultFields(manualSpecialFields.dsa_results || {});
    } else if (rtype === "flow_crossmatch") {
      const r = manualSpecialFields.flow_results || {};
      c.flow_results = {
        t_mcs: val(r.t_mcs) || "<45", t_interpretation: val(r.t_interpretation) || "Negative",
        b_mcs: val(r.b_mcs) || "<86", b_interpretation: val(r.b_interpretation) || "Negative",
        interpretation: val(r.interpretation) || "",
      };
    }
    return c;
  }

  if (rtype === "luminex_typing") {
    const lx = manualSpecialFields.luminex || { patient: {}, donor: {}, patHla: {}, donHla: {} };
    patient = emptyPerson({
      name: val(lx.patient.patient_name), gender_age: val(lx.patient.gender_age), pin: val(lx.patient.pin) || "NA",
      sample_number: val(lx.patient.sample_number) || "NA", relation: val(lx.patient.relation) || "Patient",
      diagnosis: val(lx.patient.diagnosis) || "NA", hospital_clinic: val(lx.patient.hospital_clinic),
      sample_type: val(lx.patient.sample_type) || "EDTA Blood", collection_date: val(lx.patient.collection_date),
      receipt_date: val(lx.patient.receipt_date), report_date: val(lx.patient.report_date),
      hla: collectAlleles(lx.patHla),
      remarks: val(lx.patient.remarks),
    });
    patient.comments = val(lx.patient.comments);
    const donor = emptyPerson({
      name: val(lx.donor.name), gender_age: val(lx.donor.gender_age), pin: val(lx.donor.pin) || "NA",
      sample_number: val(lx.donor.sample_number) || "NA", relation: val(lx.donor.relation),
      sample_type: val(lx.donor.sample_type) || "EDTA Blood", collection_date: val(lx.donor.collection_date),
      hla: collectAlleles(lx.donHla),
      remarks: val(lx.donor.remarks),
    });
    return {
      report_type: rtype, nabl, with_logo: state.withLogo, signature_stamp: stamp, include_gsheet_link: state.withSheetLink,
      patient, donors: [donor], rpl_reference: {},
      luminex_interpretation: lx.interpretation ? lx.interpretation.value.trim() : "",
      luminex_match_score: lx.matchScore ? lx.matchScore.value.trim() : "",
      luminex_pat_photo: lx.patPhoto || null,
      luminex_don_photo: lx.donPhoto || null,
    };
  }

  if (isKirRtype(rtype)) {
    const kir = manualSpecialFields.kir || { patient: {}, genes: {} };
    patient = emptyPerson({
      name: val(kir.patient.patient_name), gender_age: val(kir.patient.gender_age), pin: val(kir.patient.pin),
      sample_number: val(kir.patient.sample_number), hospital_mr_no: val(kir.patient.hospital_mr_no) || "NA",
      specimen: val(kir.patient.specimen) || "Blood EDTA", hospital_clinic: val(kir.patient.hospital_clinic),
      collection_date: val(kir.patient.collection_date), receipt_date: val(kir.patient.receipt_date),
      report_date: val(kir.patient.report_date),
      remarks: val(kir.patient.remarks),
      referred_by: val(kir.patient.referred_by),
    });
    patient.comments = val(kir.patient.comments);
    const genes = {};
    Object.entries(kir.genes || {}).forEach(([g, sel]) => genes[g] = sel.value);
    const kc = {
      report_type: rtype, nabl, with_logo: state.withLogo, signature_stamp: stamp, include_gsheet_link: state.withSheetLink,
      patient, donors: [], rpl_reference: {}, kir_genes: genes,
      kir_genotype_override: kir.genotypeOverride ? kir.genotypeOverride.value : "Auto",
      kir_interpretation: kir.interpretation ? kir.interpretation.value.trim() : "",
    };
    if (kir.v2) {
      kc.kir_cen_override = kir.v2.cen.value;
      kc.kir_tel_override = kir.v2.tel.value;
      kc.kir_clinical = kir.v2.clinical.value.trim();
      kc.kir_methodology = kir.v2.methodology.value.trim();
    }
    return kc;
  }

  if (["pra_class1", "pra_class2", "mixed_pra"].includes(rtype)) {
    const pra = manualSpecialFields.pra || { patient: {}, result: {} };
    patient = emptyPerson({
      name: val(pra.patient.patient_name), gender_age: "", pin: val(pra.patient.pin),
      sample_number: val(pra.patient.sample_number), hospital_clinic: val(pra.patient.hospital_clinic),
      specimen: val(pra.patient.specimen) || "Serum", collection_date: val(pra.patient.collection_date),
      receipt_date: val(pra.patient.receipt_date), report_date: val(pra.patient.report_date),
      remarks: val(pra.patient.remarks),
    });
    patient.comments = val(pra.patient.comments);
    patient.gender = val(pra.patient.gender);
    patient.age = val(pra.patient.age);
    const c = { report_type: rtype, nabl, with_logo: state.withLogo, signature_stamp: stamp, include_gsheet_link: state.withSheetLink, patient, donors: [], rpl_reference: {} };
    if (rtype === "mixed_pra") {
      c.pra_percentage_1 = val(pra.result.pra_percentage_1); c.pra_result_1 = val(pra.result.pra_result_1);
      c.pra_percentage_2 = val(pra.result.pra_percentage_2); c.pra_result_2 = val(pra.result.pra_result_2);
    } else {
      c.pra_percentage = val(pra.result.pra_percentage); c.pra_result = val(pra.result.pra_result);
      c.pra_class = rtype === "pra_class2" ? "II" : "I";
    }
    return c;
  }

  if (rtype === "sab_class1" || rtype === "sab_class2") {
    const sab = manualSpecialFields.sab || { patient: {} };
    patient = emptyPerson({
      name: val(sab.patient.patient_name), gender_age: val(sab.patient.gender_age),
      hospital_mr_no: val(sab.patient.hospital_mr_no) || "NA", specimen: val(sab.patient.specimen) || "Serum",
      hospital_clinic: val(sab.patient.hospital_clinic), pin: val(sab.patient.pin),
      sample_number: val(sab.patient.sample_number), collection_date: val(sab.patient.collection_date),
      receipt_date: val(sab.patient.receipt_date), report_date: val(sab.patient.report_date),
      remarks: val(sab.patient.remarks),
    });
    patient.comments = val(sab.patient.comments);
    const c = {
      report_type: rtype, nabl, with_logo: state.withLogo, signature_stamp: stamp, include_gsheet_link: state.withSheetLink,
      patient, donors: [], rpl_reference: {},
      sab_alleles: parseSabAlleleTextLocal(sab.alleleTextarea ? sab.alleleTextarea.value : ""),
      sab_chart_bytes: sab.chartBytes || null,
      sab_class: sab.classSelect ? sab.classSelect.value : (rtype === "sab_class2" ? "II" : "I"),
    };
    return c;
  }

  
  patient = emptyPerson({
    name: val(manualFields.patient_name), gender_age: val(manualFields.gender_age),
    hospital_mr_no: val(manualFields.hospital_mr_no) || "NA", diagnosis: val(manualFields.diagnosis),
    referred_by: val(manualFields.referred_by), hospital_clinic: val(manualFields.hospital_clinic),
    pin: val(manualFields.pin), sample_number: val(manualFields.sample_number),
    specimen: val(manualFields.specimen) || "Blood - EDTA", collection_date: val(manualFields.collection_date),
    receipt_date: val(manualFields.receipt_date), report_date: val(manualFields.report_date),
    remarks: val(manualFields.remarks),
    gsheet_url: val(manualFields.gsheet_url),
    hla: Object.keys(manualHlaFields).length ? collectAlleles(manualHlaFields) : emptyHla(),
    photo_bytes: (rtype === "ngs_photo" || rtype === "loci11_photo" || rtype === "loci11_photo_v2" || rtype === "single_luminex" || rtype === "single_hla_photo")
      ? (manualPatientPhoto.bytes || null) : null,
  });

  if (MULTI_DONOR_RTYPES.includes(rtype) && manualDonorFields.length) {
    donors = manualDonorFields.map((df, i) => {
      const dhf = manualDonorHlaFields[i] || {};
      const photoRef = manualDonorPhotoBytes[i] || { bytes: null };
      return emptyPerson({
        name: val(df.name), gender_age: val(df.gender_age), relationship: val(df.relationship),
        hospital_mr_no: val(df.hospital_mr_no) || "NA", diagnosis: val(df.diagnosis),
        referred_by: val(df.referred_by), hospital_clinic: val(df.hospital_clinic),
        pin: val(df.pin) || "NA", sample_number: val(df.sample_number) || "NA",
        specimen: val(df.specimen) || "Blood - EDTA",
        collection_date: val(df.collection_date), receipt_date: val(df.receipt_date),
        report_date: val(df.report_date), match: val(df.match), remarks: val(df.remarks),
        hla: Object.keys(dhf).length ? collectAlleles(dhf) : emptyHla(),
        photo_bytes: (rtype === "ngs_photo" || rtype === "loci11_photo" || rtype === "loci11_photo_v2") ? (photoRef.bytes || null) : null,
      });
    });
  }

  const c = { report_type: rtype, nabl, with_logo: state.withLogo, signature_stamp: stamp, include_gsheet_link: state.withSheetLink, patient, donors, rpl_reference: {} };

  if (isRplRtype(rtype) && manualSpecialFields.rpl_hla_c) {
    c.rpl_reference = { hla_c_patient: manualSpecialFields.rpl_hla_c.value.trim() };
  }
  if (isCoupleRtype(rtype) && manualSpecialFields.rpl_hla_c_donor) {
    c.rpl_reference.hla_c_donor = manualSpecialFields.rpl_hla_c_donor.value.trim();
  }
  if (isCoupleRtype(rtype) && manualSpecialFields.rpl_match_pct) {
    c.rpl_reference.match_pct_override = manualSpecialFields.rpl_match_pct.value.trim();
    c.rpl_reference.class2_pct_override = manualSpecialFields.rpl_class2_pct.value.trim();
  }
  if (rtype === "single_locus") {
    
    c.locus = manualSpecialFields.sl_locus ? manualSpecialFields.sl_locus.value.trim() : "";
    c.sl_allele1 = manualSpecialFields.sl_allele1 ? manualSpecialFields.sl_allele1.value.trim() : "";
    c.sl_allele2 = manualSpecialFields.sl_allele2 ? manualSpecialFields.sl_allele2.value.trim() : "";
    c.sl_note = manualSpecialFields.sl_note ? manualSpecialFields.sl_note.value.trim() : "";
  }
  if (rtype === "hla_c") {
    
    c.hlac_allele1 = manualSpecialFields.hc_allele1 ? manualSpecialFields.hc_allele1.value.trim() : "";
    c.hlac_allele2 = manualSpecialFields.hc_allele2 ? manualSpecialFields.hc_allele2.value.trim() : "";
    c.hlac_remark = manualSpecialFields.hc_remark ? manualSpecialFields.hc_remark.value.trim() : "";
  }
  if (rtype === "ngs_photo") {
    c.ngs_photo_interpretation = manualSpecialFields.ngs_photo_interpretation
      ? manualSpecialFields.ngs_photo_interpretation.value.trim() : "";
  }
  if (manualSpecialFields.methodology) {
    c.methodology = manualSpecialFields.methodology.value.trim();
  }
  if (manualSpecialFields.imgt_release) {
    c.imgt_release = manualSpecialFields.imgt_release.value.trim();
  }
  if (manualSpecialFields.typing_status) {
    c.typing_status = manualSpecialFields.typing_status.value.trim();
  }
  if (manualSpecialFields.kit) {
    c.kit = manualSpecialFields.kit.value;
  }

  return c;
}




// Mirrors the backend's rule in _maybe_attach_allele_detail_link: a
// gsheet_url the lab typed in by hand is left alone; only an empty field or
// one already pointing at our own generated sheet gets refreshed, so the
// "Allele Details URL" input shows the same link the preview/report just used.
function _syncGsheetUrlFromPreview(patient, url, inputId) {
  if (!patient || !url) return;
  const current = (patient.gsheet_url || "").trim();
  if (current && !current.includes("/hla/allele-detail/")) return;
  if (current === url) return;
  patient.gsheet_url = url;
  const input = document.getElementById(inputId);
  if (input && document.activeElement !== input) input.value = url;
}

function scheduleManualPreview() {
  _refreshNgsPhotoInterp();
  _refreshLuminexInterp();
  _refreshFlowInterp();
  clearTimeout(state.previewTimer);
  state.previewTimer = setTimeout(refreshManualPreview, 600);
}

function scheduleBulkPreview(i) {
  clearTimeout(state._bulkPreviewTimer);
  state._bulkPreviewTimer = setTimeout(() => previewBulkCase(i), 600);
}

async function refreshManualPreview() {
  const statusEl = document.getElementById("manualPreviewStatus");
  const body = document.getElementById("manualPreviewBody");
  _pdfTokens["manual"] = (_pdfTokens["manual"] || 0) + 1;
  const myTok = _pdfTokens["manual"];
  try {
    const c = collectManualCase();
    const isSab = c.report_type === "sab_class1" || c.report_type === "sab_class2";

    if (isCoupleRtype(c.report_type) && c.donors && c.donors[0] &&
        manualSpecialFields.rpl_match_pct && manualSpecialFields.rpl_class2_pct) {
      const overallInput = manualSpecialFields.rpl_match_pct;
      const class2Input = manualSpecialFields.rpl_class2_pct;
      if (overallInput.dataset.userEdited !== "1" || class2Input.dataset.userEdited !== "1") {
        try {
          const computed = await apiPost("/hla/compute-rpl-reference", { patient: c.patient, donor: c.donors[0] });
          if (overallInput.dataset.userEdited !== "1") overallInput.value = (computed.match_pct || "").replace("%", "");
          if (class2Input.dataset.userEdited !== "1") class2Input.value = (computed.class2_pct || "").replace("%", "");
        } catch (e) { /* leave fields as-is if computation fails */ }
      }
    }

    const hasPreviewableContent = isSab
      ? ((c.patient && c.patient.name) || (c.sab_alleles && c.sab_alleles.length))
      : (c.patient && c.patient.name);
    if (!hasPreviewableContent) {
      body.innerHTML = '<div class="preview-placeholder">Fill in patient details to see a live preview.</div>';
      if (statusEl) statusEl.textContent = "";
      return;
    }
    if (statusEl) statusEl.textContent = "Generating...";
    body.innerHTML = '<div class="preview-placeholder" style="padding-top:40px;">Generating preview...</div>';
    const resp = await apiPost("/hla/preview", { case: c });
    if (_pdfTokens["manual"] !== myTok) return;
    if (!resp.preview_url) throw new Error("No preview URL returned.");
    _syncGsheetUrlFromPreview(c.patient, resp.patient_gsheet_url, "man_gsheet_url");
    const pdfResp = await fetch(resp.preview_url + "?t=" + Date.now(), { cache: "no-store" });
    if (!pdfResp.ok) throw new Error("PDF not found (" + pdfResp.status + ")");
    const buf = await pdfResp.arrayBuffer();
    if (_pdfTokens["manual"] !== myTok) return;
    body.innerHTML = "";
    await renderPdfToCanvas(buf, body, myTok, "manual");
    if (_pdfTokens["manual"] === myTok && statusEl) statusEl.textContent = "Updated " + new Date().toLocaleTimeString();
  } catch (e) {
    if (_pdfTokens["manual"] === myTok) {
      if (statusEl) statusEl.textContent = "Preview error.";
      body.innerHTML = '<div class="preview-placeholder">Preview error.</div>';
    }
  }
}

async function generateManual() {
  const c = collectManualCase();
  if (!c.patient || !c.patient.name) { showToast("Patient Name is required.", "error"); return; }
  const outputInput = document.getElementById("manualOutputInput");
  const dirHandle = outputInput && _dirHandles[outputInput.id];
  const outputDir = val(outputInput);
  if (!dirHandle && !outputDir) {
    showToast("Select an output folder before generating.", "error");
    return;
  }
  try {
    const resp = await apiPost("/hla/generate", { case: c, output_dir: dirHandle ? undefined : (outputDir || undefined) });
    if (dirHandle && resp.download_url) {
      const pdfResp = await fetch(resp.download_url + "?t=" + Date.now(), { cache: "no-store" });
      if (!pdfResp.ok) throw new Error("Download failed (" + pdfResp.status + ")");
      const blob = await pdfResp.blob();
      const fh = await dirHandle.getFileHandle(resp.filename, { create: true });
      const writable = await fh.createWritable();
      await writable.write(blob);
      await writable.close();
    }
    showToast("Generated: " + resp.filename, "success");
    refreshManualPreview();
  } catch (e) {
    showToast("Error: " + e.message, "error");
  }
}




function showInputModal(title, defaultValue) {
  return new Promise(resolve => {
    const backdrop = el("div", { class: "hla-modal-backdrop" });
    const input = el("input", { type: "text", value: defaultValue });
    const okBtn = el("button", { style: "background:var(--primary);color:#fff;border-color:var(--primary);" }, "Save");
    const cancelBtn = el("button", { style: "background:transparent;color:var(--text-muted);border-color:var(--input-border);" }, "Cancel");
    const modal = el("div", { class: "hla-modal" }, [
      el("h4", {}, title),
      input,
      el("div", { class: "hla-modal-actions" }, [cancelBtn, okBtn]),
    ]);
    backdrop.appendChild(modal);
    document.body.appendChild(backdrop);
    input.focus(); input.select();
    const done = val => { document.body.removeChild(backdrop); resolve(val); };
    okBtn.addEventListener("click", () => done(input.value.trim() || null));
    cancelBtn.addEventListener("click", () => done(null));
    input.addEventListener("keydown", e => { if (e.key === "Enter") done(input.value.trim() || null); if (e.key === "Escape") done(null); });
    backdrop.addEventListener("click", e => { if (e.target === backdrop) done(null); });
  });
}

function _pickDraftFile() {
  return new Promise(resolve => {
    const input = el("input", { type: "file", accept: ".json", class: "hidden" });
    document.body.appendChild(input);
    input.addEventListener("change", () => {
      resolve(input.files[0] || null);
      document.body.removeChild(input);
    });
    input.click();
  });
}

function _readJsonFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = e => {
      try { resolve(JSON.parse(e.target.result)); }
      catch (ex) { reject(ex); }
    };
    reader.onerror = () => reject(new Error("Could not read file"));
    reader.readAsText(file);
  });
}




async function saveDraft(scope) {
  let defaultName = scope === "manual" ? "single_entry_draft" : "bulk_draft";
  if (scope === "manual") {
    try {
      const c = collectManualCase();
      if (c && c.patient && c.patient.name && c.patient.name.trim()) {
        defaultName = c.patient.name.trim();
      }
    } catch (e) {  }
  }
  const name = await showInputModal("Save Draft", defaultName);
  if (!name) return;
  const data = scope === "manual" ? { rtype: state.rtype, case: collectManualCase() } : { cases: state.bulkCases };
  const filename = `HLA_${_sanitizeFilename(name)}_${_todayStamp()}.json`;
  _downloadJson(data, filename);
  showToast("Draft saved to your Downloads folder: " + filename, "success");
}

async function loadDraftFromPdf(file) {
  const fd = new FormData();
  fd.append("file", file);
  try {
    showToast("Reading PDF…");
    const r = await fetch("/hla/pdf-to-draft", { method: "POST", body: fd });
    if (!r.ok) throw await uploadError(r, { files: [file] });
    const result = await r.json();
    state.rtype = result.rtype || (result.case && result.case.report_type) || "single_hla";
    document.getElementById("templateSelect").value = Object.keys(TEMPLATE_TO_RTYPE).find(k => TEMPLATE_TO_RTYPE[k] === state.rtype) || "With CL";
    renderManualForm();
    setTimeout(() => populateManualForm(result.case), 50);
    showToast("Loaded from PDF: " + ((result.case.patient || {}).name || file.name), "success");
  } catch (e) {
    showToast("Could not read this PDF: " + e.message, "error");
  }
}

async function loadDraft(scope) {
  try {
    const file = await _pickDraftFile();
    if (!file) return;
    const data = await _readJsonFile(file);
    if (scope === "manual" && data.case) {
      state.rtype = data.rtype || "single_hla";
      document.getElementById("templateSelect").value = Object.keys(TEMPLATE_TO_RTYPE).find(k => TEMPLATE_TO_RTYPE[k] === state.rtype) || "With CL";
      renderManualForm();
      setTimeout(() => populateManualForm(data.case), 50);
    } else if (scope === "bulk" && data.cases) {
      state.bulkCases = data.cases;
      renderBulkList();
    } else {
      showToast("This draft file doesn't match the expected format for this tab.", "error");
      return;
    }
    showToast("Draft loaded: " + file.name, "success");
  } catch (e) { showToast("Error loading draft: " + e.message, "error"); }
}

function populateManualForm(c) {
  const rtype = c.report_type || state.rtype;
  const p = c.patient || {};
  function set(input, value) { if (input && value != null && String(value).trim()) input.value = value; }

  if (CROSSMATCH_RTYPES.includes(rtype)) {
    const xf = manualSpecialFields.crossmatch;
    if (xf) {
      set(xf.patient.name, p.name); set(xf.patient.gender_age, p.gender_age); set(xf.patient.pin, p.pin);
      set(xf.patient.sample_number, p.sample_number); set(xf.patient.diagnosis, p.diagnosis);
      set(xf.patient.hospital_clinic, p.hospital_clinic); set(xf.patient.sample_type, p.sample_type);
      set(xf.patient.referred_by, p.referred_by);
      set(xf.patient.collection_date, p.collection_date); set(xf.patient.receipt_date, p.receipt_date);
      set(xf.patient.report_date, p.report_date); set(xf.patient.remarks, p.remarks); set(xf.patient.comments, p.comments);
      if (p.photo_bytes) xf.patientPhoto = p.photo_bytes;
      const d = (c.donors && c.donors[0]) || {};
      set(xf.donor.name, d.name); set(xf.donor.gender_age, d.gender_age); set(xf.donor.pin, d.pin);
      set(xf.donor.sample_number, d.sample_number); set(xf.donor.relationship, d.relationship);
      set(xf.donor.sample_type, d.sample_type); set(xf.donor.collection_date, d.collection_date);
      set(xf.donor.receipt_date, d.receipt_date); set(xf.donor.report_date, d.report_date);
      set(xf.donor.remarks, d.remarks);
      if (d.photo_bytes) xf.donorPhoto = d.photo_bytes;
    }
    if (rtype === "cdc_crossmatch" && c.cdc_results && manualSpecialFields.cdc_results) {
      const r = manualSpecialFields.cdc_results, src = c.cdc_results;
      if (r.t_cell) r.t_cell.value = src.t_cell || "Negative";
      if (r.b_cell) r.b_cell.value = src.b_cell || "Negative";
      set(r.t_with_dtt, src.t_with_dtt); set(r.b_with_dtt, src.b_with_dtt);
    } else if (rtype === "dsa_crossmatch" && c.dsa_results && manualSpecialFields.dsa_results) {
      const r = manualSpecialFields.dsa_results, src = c.dsa_results;
      set(r.class1_result, src.class1_result); set(r.class1_mfi, src.class1_mfi); set(r.class1_cutoff, src.class1_cutoff);
      set(r.class2_result, src.class2_result); set(r.class2_mfi, src.class2_mfi); set(r.class2_cutoff, src.class2_cutoff);
    } else if (rtype === "dsa_fertility" && c.dsa_results && manualSpecialFields.dsa_results) {
      fillDsaFertilityResultFields(manualSpecialFields.dsa_results, c.dsa_results);
    } else if (rtype === "flow_crossmatch" && c.flow_results && manualSpecialFields.flow_results) {
      const r = manualSpecialFields.flow_results, src = c.flow_results;
      set(r.t_mcs, src.t_mcs); set(r.t_interpretation, src.t_interpretation);
      set(r.b_mcs, src.b_mcs); set(r.b_interpretation, src.b_interpretation);
      set(r.interpretation, src.interpretation);
      _flowTLastAutoInterp = src.t_interpretation || "";
      _flowBLastAutoInterp = src.b_interpretation || "";
    }
    scheduleManualPreview();
    return;
  }

  if (rtype === "luminex_typing") {
    const lx = manualSpecialFields.luminex;
    if (lx) {
      set(lx.patient.patient_name, p.name); set(lx.patient.gender_age, p.gender_age); set(lx.patient.pin, p.pin);
      set(lx.patient.sample_number, p.sample_number); set(lx.patient.diagnosis, p.diagnosis);
      set(lx.patient.hospital_clinic, p.hospital_clinic); set(lx.patient.relation, p.relation);
      set(lx.patient.sample_type, p.sample_type); set(lx.patient.collection_date, p.collection_date);
      set(lx.patient.receipt_date, p.receipt_date); set(lx.patient.report_date, p.report_date);
      set(lx.patient.remarks, p.remarks); set(lx.patient.comments, p.comments);
      if (c.luminex_pat_photo || p.photo_bytes) lx.patPhoto = c.luminex_pat_photo || p.photo_bytes;
      if (p.hla) Object.entries(lx.patHla).forEach(([locus, [a1, a2]]) => { const pair = p.hla[locus] || ["", ""]; a1.value = pair[0] || ""; a2.value = pair[1] || ""; });
      const d = (c.donors && c.donors[0]) || {};
      set(lx.donor.name, d.name); set(lx.donor.gender_age, d.gender_age); set(lx.donor.pin, d.pin);
      set(lx.donor.sample_number, d.sample_number); set(lx.donor.relation, d.relation);
      set(lx.donor.sample_type, d.sample_type); set(lx.donor.collection_date, d.collection_date);
      set(lx.donor.remarks, d.remarks);
      if (c.luminex_don_photo || d.photo_bytes) lx.donPhoto = c.luminex_don_photo || d.photo_bytes;
      if (d.hla) Object.entries(lx.donHla).forEach(([locus, [a1, a2]]) => { const pair = d.hla[locus] || ["", ""]; a1.value = pair[0] || ""; a2.value = pair[1] || ""; });
      if (lx.matchScore) set(lx.matchScore, c.luminex_match_score || "");
      const _savedLxInterp = c.luminex_interpretation || "";
      if (lx.interpretation) { lx.interpretation.value = _savedLxInterp; _luminexLastAutoInterp = _savedLxInterp; }
    }
    scheduleManualPreview();
    return;
  }

  if (isKirRtype(rtype)) {
    const kir = manualSpecialFields.kir;
    if (kir) {
      set(kir.patient.patient_name, p.name); set(kir.patient.gender_age, p.gender_age); set(kir.patient.pin, p.pin);
      set(kir.patient.sample_number, p.sample_number); set(kir.patient.hospital_mr_no, p.hospital_mr_no);
      set(kir.patient.specimen, p.specimen); set(kir.patient.hospital_clinic, p.hospital_clinic);
      set(kir.patient.collection_date, p.collection_date); set(kir.patient.receipt_date, p.receipt_date);
      set(kir.patient.report_date, p.report_date); set(kir.patient.remarks, p.remarks); set(kir.patient.comments, p.comments);
      if (c.kir_genes) Object.entries(kir.genes).forEach(([g, sel]) => { if (c.kir_genes[g]) sel.value = _normalizeKirGeneVal(c.kir_genes[g]); });
      if (kir.genotypeOverride && c.kir_genotype_override) kir.genotypeOverride.value = c.kir_genotype_override;
      if (kir.interpretation) set(kir.interpretation, c.kir_interpretation);
      set(kir.patient.referred_by, p.referred_by);
      if (kir.v2) _setKirV2Inputs(kir.v2, c);
    }
    scheduleManualPreview();
    return;
  }

  if (["pra_class1", "pra_class2", "mixed_pra"].includes(rtype)) {
    const pra = manualSpecialFields.pra;
    if (pra) {
      set(pra.patient.patient_name, p.name); set(pra.patient.gender, p.gender); set(pra.patient.age, p.age);
      set(pra.patient.specimen, p.specimen); set(pra.patient.hospital_clinic, p.hospital_clinic);
      set(pra.patient.pin, p.pin); set(pra.patient.sample_number, p.sample_number);
      set(pra.patient.collection_date, p.collection_date); set(pra.patient.receipt_date, p.receipt_date);
      set(pra.patient.report_date, p.report_date); set(pra.patient.remarks, p.remarks); set(pra.patient.comments, p.comments);
      if (rtype === "mixed_pra") {
        set(pra.result.pra_percentage_1, c.pra_percentage_1); set(pra.result.pra_result_1, c.pra_result_1);
        set(pra.result.pra_percentage_2, c.pra_percentage_2); set(pra.result.pra_result_2, c.pra_result_2);
      } else {
        set(pra.result.pra_percentage, c.pra_percentage); set(pra.result.pra_result, c.pra_result);
      }
    }
    scheduleManualPreview();
    return;
  }

  if (rtype === "sab_class1" || rtype === "sab_class2") {
    const sab = manualSpecialFields.sab;
    if (sab) {
      set(sab.patient.patient_name, p.name); set(sab.patient.gender_age, p.gender_age);
      set(sab.patient.hospital_mr_no, p.hospital_mr_no); set(sab.patient.specimen, p.specimen);
      set(sab.patient.hospital_clinic, p.hospital_clinic); set(sab.patient.pin, p.pin);
      set(sab.patient.sample_number, p.sample_number); set(sab.patient.collection_date, p.collection_date);
      set(sab.patient.receipt_date, p.receipt_date); set(sab.patient.report_date, p.report_date);
      set(sab.patient.remarks, p.remarks); set(sab.patient.comments, p.comments);
      if (sab.classSelect) sab.classSelect.value = c.sab_class || (rtype === "sab_class2" ? "II" : "I");
      if (sab.alleleTextarea) sab.alleleTextarea.value = (c.sab_alleles || []).map(([a, m]) => `${a},${m}`).join("\n");
      if (c.sab_chart_bytes) {
        sab.chartBytes = c.sab_chart_bytes;
        if (sab.chartStatus) sab.chartStatus.textContent = "Chart loaded from draft.";
      }
      const praMatch = String(p.remarks || "").match(/(\d+(?:\.\d+)?)\s*%/);
      if (praMatch && sab.praInput) sab.praInput.value = praMatch[1];
    }
    scheduleManualPreview();
    return;
  }

  
  Object.entries(manualFields).forEach(([key, input]) => {
    const map = { patient_name: "name" };
    const pk = map[key] || key;
    if (p[pk] != null) input.value = p[pk];
  });
  if (p.hla) {
    Object.entries(manualHlaFields).forEach(([locus, [a1, a2]]) => {
      const pair = p.hla[locus] || ["", ""];
      a1.value = pair[0] || ""; a2.value = pair[1] || "";
    });
  }
  if ((rtype === "ngs_photo" || rtype === "loci11_photo" || rtype === "loci11_photo_v2" || rtype === "single_luminex" || rtype === "single_hla_photo") && p.photo_bytes) manualPatientPhoto.bytes = p.photo_bytes;

  if (MULTI_DONOR_RTYPES.includes(rtype) && Array.isArray(c.donors)) {
    const sectionTitle = isCoupleRtype(rtype) ? "Spouse / Donor" : "Donor";
    while (manualDonorFields.length < c.donors.length) addManualDonorCard(rtype, sectionTitle);
    c.donors.forEach((d, i) => {
      const df = manualDonorFields[i];
      if (!df) return;
      Object.keys(df).forEach(key => { if (d[key] != null) df[key].value = d[key]; });
      const dhf = manualDonorHlaFields[i];
      if (dhf && d.hla) {
        Object.entries(dhf).forEach(([locus, [a1, a2]]) => {
          const pair = d.hla[locus] || ["", ""];
          a1.value = pair[0] || ""; a2.value = pair[1] || "";
        });
      }
      if ((rtype === "ngs_photo" || rtype === "loci11_photo" || rtype === "loci11_photo_v2") && d.photo_bytes && manualDonorPhotoBytes[i]) manualDonorPhotoBytes[i].bytes = d.photo_bytes;
    });
  }

  if (isRplRtype(rtype) && manualSpecialFields.rpl_hla_c) {
    manualSpecialFields.rpl_hla_c.value = (c.rpl_reference && c.rpl_reference.hla_c_patient) || "";
  }
  if (isCoupleRtype(rtype) && manualSpecialFields.rpl_hla_c_donor) {
    manualSpecialFields.rpl_hla_c_donor.value = (c.rpl_reference && c.rpl_reference.hla_c_donor) || "";
  }
  if (isCoupleRtype(rtype) && manualSpecialFields.rpl_match_pct) {
    const _ovMatch = (c.rpl_reference && c.rpl_reference.match_pct_override) || "";
    const _ovClass2 = (c.rpl_reference && c.rpl_reference.class2_pct_override) || "";
    manualSpecialFields.rpl_match_pct.value = _ovMatch;
    manualSpecialFields.rpl_class2_pct.value = _ovClass2;
    if (_ovMatch) manualSpecialFields.rpl_match_pct.dataset.userEdited = "1";
    if (_ovClass2) manualSpecialFields.rpl_class2_pct.dataset.userEdited = "1";
  }
  if (rtype === "single_locus") {
    if (manualSpecialFields.sl_locus) manualSpecialFields.sl_locus.value = c.locus || "";
    if (manualSpecialFields.sl_allele1) manualSpecialFields.sl_allele1.value = c.sl_allele1 || "";
    if (manualSpecialFields.sl_allele2) manualSpecialFields.sl_allele2.value = c.sl_allele2 || "";
    if (manualSpecialFields.sl_note) manualSpecialFields.sl_note.value = c.sl_note || "";
  }
  if (rtype === "hla_c") {
    if (manualSpecialFields.hc_allele1) manualSpecialFields.hc_allele1.value = c.hlac_allele1 || "";
    if (manualSpecialFields.hc_allele2) manualSpecialFields.hc_allele2.value = c.hlac_allele2 || "";
    if (manualSpecialFields.hc_remark) manualSpecialFields.hc_remark.value = c.hlac_remark || "";
  }
  if (rtype === "ngs_photo" && manualSpecialFields.ngs_photo_interpretation) {
    const _savedInterp = c.ngs_photo_interpretation || "";
    manualSpecialFields.ngs_photo_interpretation.value = _savedInterp;
    _ngsPhotoLastAutoInterp = _savedInterp;
  }
  if (manualSpecialFields.methodology) {
    manualSpecialFields.methodology.value = c.methodology || "";
  }
  if (manualSpecialFields.imgt_release) {
    manualSpecialFields.imgt_release.value = c.imgt_release || "";
  }
  if (manualSpecialFields.typing_status) {
    manualSpecialFields.typing_status.value = c.typing_status === "Incomplete" ? "Incomplete" : "Complete";
  }
  if (manualSpecialFields.kit) {
    manualSpecialFields.kit.value = c.kit || "";
  }

  scheduleManualPreview();
}

function _downloadJson(data, filename) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

function _sanitizeFilename(s) {
  return String(s || "").trim().replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "patient";
}

function _todayStamp() {
  const d = new Date();
  const pad = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function saveBulkDraft() {
  if (!state.bulkCases.length) { showToast("No cases to save.", "error"); return; }
  const filename = `hla_bulk_draft_${_todayStamp()}.json`;
  _downloadJson(state.bulkCases, filename);
  showToast("Draft downloaded: " + filename, "success");
}

function saveSelectedDraft() {
  if (!state.bulkSelected.size) { showToast("No cases selected.", "error"); return; }
  const idxs = Array.from(state.bulkSelected).sort((a, b) => a - b);
  const cases = idxs.map(i => state.bulkCases[i]);
  const firstName = _sanitizeFilename((cases[0].patient || {}).name);
  const filename = cases.length > 1
    ? `${firstName}_and_${cases.length - 1}_more_draft.json`
    : `${firstName}_draft.json`;
  _downloadJson(cases, filename);
  showToast("Draft downloaded: " + filename, "success");
}

function loadBulkDraft() {
  document.getElementById("bulkDraftFileInput").click();
}

function _onBulkDraftFileChange(input) {
  const file = input.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (e) => {
    try {
      const cases = JSON.parse(e.target.result);
      if (!Array.isArray(cases)) throw new Error("Expected a JSON array of cases.");
      state.bulkCases = cases;
      state.bulkSelected = new Set(cases.map((_, i) => i));
      renderBulkList();
      updateBulkSelectedCount();
      showToast("Loaded " + cases.length + " case" + (cases.length > 1 ? "s" : "") + " from draft.", "success");
    } catch (err) {
      showToast("Invalid draft file: " + err.message, "error");
    }
    input.value = "";
  };
  reader.readAsText(file);
}

function updateBulkSelectedCount() {
  const el = document.getElementById("bulkSelectedCount");
  if (el) el.textContent = state.bulkSelected.size + " of " + state.bulkCases.length + " selected";
}

function toggleBulkGenBar() {
  const panel = document.getElementById("bulkBottomControls");
  const btn = document.getElementById("bulkBottomToggle");
  if (!panel) return;
  const collapsed = panel.classList.toggle("collapsed");
  if (btn) btn.classList.toggle("collapsed", collapsed);
}




function initBulkTab() {
  const fi = document.getElementById("bulkFileInput");
  const zone = document.getElementById("bulkExcelZone");
  const ri = document.getElementById("bulkResultFileInput");
  const rzone = document.getElementById("bulkResultZone");

  function updateExcelLabel(name) {
    document.getElementById("bulkDropzoneLabel").textContent = name;
  }
  function updateResultLabel(name) {
    document.getElementById("bulkResultDropzoneLabel").textContent = name;
  }

  zone.addEventListener("dragover", e => { e.preventDefault(); zone.classList.add("dragover"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("dragover"));
  zone.addEventListener("drop", e => {
    e.preventDefault(); zone.classList.remove("dragover");
    if (e.dataTransfer.files.length) {
      const dt = e.dataTransfer;
      const fileArr = Array.from(dt.files).filter(f => /\.(xlsx?|csv)$/i.test(f.name));
      if (!fileArr.length) { showToast("Please drop an Excel or CSV file (.xlsx / .xls / .csv).", "error"); return; }
      const dataTransfer = new DataTransfer();
      dataTransfer.items.add(fileArr[0]);
      fi.files = dataTransfer.files;
      updateExcelLabel(fi.files[0].name);
      parseBulkExcel();
    }
  });

  fi.addEventListener("change", () => {
    if (fi.files.length) {
      updateExcelLabel(fi.files[0].name);
      parseBulkExcel();
    }
  });

  rzone.addEventListener("dragover", e => { e.preventDefault(); rzone.classList.add("dragover"); });
  rzone.addEventListener("dragleave", () => rzone.classList.remove("dragover"));
  rzone.addEventListener("drop", e => {
    e.preventDefault(); rzone.classList.remove("dragover");
    if (e.dataTransfer.files.length) {
      const dt = e.dataTransfer;
      const fileArr = Array.from(dt.files).filter(f => /\.(csv|xlsx)$/i.test(f.name));
      if (!fileArr.length) { showToast("Please drop a Result file (.csv / .xlsx).", "error"); return; }
      const dataTransfer = new DataTransfer();
      dataTransfer.items.add(fileArr[0]);
      ri.files = dataTransfer.files;
      updateResultLabel(ri.files[0].name);
      if (fi.files.length) parseBulkExcel();
    }
  });

  ri.addEventListener("change", () => {
    if (ri.files.length) {
      updateResultLabel(ri.files[0].name);
      if (fi.files.length) parseBulkExcel();
    }
  });

  const bulkOutputBtn = document.getElementById("bulkOutputBrowseBtn");
  bulkOutputBtn.addEventListener("click", () => browseOutputFolder(document.getElementById("bulkOutputInput"), bulkOutputBtn));

  document.getElementById("bulkSearchBox").addEventListener("input", renderBulkList);
  document.getElementById("bulkSelectAllBtn").addEventListener("click", () => {
    state.bulkCases.forEach((_, i) => state.bulkSelected.add(i));
    renderBulkList(); updateBulkSelectedCount();
  });
  document.getElementById("bulkDeselectAllBtn").addEventListener("click", () => {
    state.bulkSelected.clear();
    renderBulkList(); updateBulkSelectedCount();
  });
  const pairBtn = document.getElementById("bulkPairCoupleBtn");
  if (pairBtn) pairBtn.addEventListener("click", pairSelectedAsCouple);
  document.getElementById("bulkGenAllBtn").addEventListener("click", () => generateBulk("all"));
  document.getElementById("bulkGenSelectedBtn").addEventListener("click", () => generateBulk("selected"));
  document.getElementById("bulkGenCurrentBtn").addEventListener("click", () => generateBulk("current"));
  const draftFileInput = document.getElementById("bulkDraftFileInput");
  if (draftFileInput) draftFileInput.addEventListener("change", () => _onBulkDraftFileChange(draftFileInput));

  const sabKitSelect = document.getElementById("bulkSabKitSelect");
  SAB_KIT_NAMES.forEach(k => sabKitSelect.appendChild(el("option", { value: k }, k)));
  const sabFileInput = document.getElementById("bulkSabFileInput");
  document.getElementById("bulkSabImportBtn").addEventListener("click", () => sabFileInput.click());
  sabFileInput.addEventListener("change", async () => {
    const activeTab = document.querySelector(".tab.active")?.dataset.tab;
    if (activeTab === "manual") {
      await importSabToManual(sabFileInput, sabKitSelect);
    } else {
      await importBulkSabExcel(sabFileInput, sabKitSelect);
    }
  });
}

async function importSabToManual(sabFileInput, sabKitSelect) {
  if (!sabFileInput.files.length) return;
  const fileName = sabFileInput.files[0].name;
  const statusEl = document.getElementById("bulkSabImportStatus");
  statusEl.textContent = "Parsing…";
  try {
    const fd = new FormData();
    fd.append("file", sabFileInput.files[0]);
    fd.append("kit", sabKitId(sabKitSelect.value));
    const r = await fetch("/hla/parse-sab-excel", { method: "POST", body: fd });
    if (!r.ok) throw await uploadError(r, sabFileInput);
    const data = await r.json();
    let rtype = state.rtype === "sab_class2" ? "sab_class2" : "sab_class1";
    if (data.sab_class === "I" || data.sab_class === "II") {
      rtype = data.sab_class === "II" ? "sab_class2" : "sab_class1";
    } else {
      showToast("Could not detect SAB Class from this file — keeping the currently selected class. Set the SAB Class dropdown manually if it's wrong.", "info");
    }

    capturePatientForRestore();
    const hadPatient = !!(state.savedPatient && (state.savedPatient.name || state.savedPatient.pin));

    if (state.rtype !== rtype) {
      state.rtype = rtype;
      const templateSelect = document.getElementById("templateSelect");
      if (templateSelect) templateSelect.value = RTYPE_TO_TEMPLATE_NAME[rtype] || "SAB Class I";
      renderManualForm();
      if (hadPatient) restorePatientAfterRender();
    }

    if (manualSpecialFields.sab) {
      applySabImportData(manualSpecialFields.sab, data, !hadPatient);
    }
    statusEl.textContent = "Imported: " + fileName;
    showToast("SAB Excel imported into Single Entry form.", "success");
  } catch (e) {
    statusEl.textContent = "";
    showToast("SAB import error: " + e.message, "error");
  } finally {
    sabFileInput.value = "";
  }
}

async function importBulkSabExcel(sabFileInput, sabKitSelect) {
  if (!sabFileInput.files.length) return;
  const fileName = sabFileInput.files[0].name;
  const statusEl = document.getElementById("bulkSabImportStatus");
  statusEl.textContent = "Parsing…";
  try {
    const fd = new FormData();
    fd.append("file", sabFileInput.files[0]);
    fd.append("kit", sabKitId(sabKitSelect.value));
    const r = await fetch("/hla/parse-sab-excel", { method: "POST", body: fd });
    if (!r.ok) throw await uploadError(r, sabFileInput);
    const data = await r.json();
    const detectedClass = (data.sab_class === "I" || data.sab_class === "II") ? data.sab_class : null;
    const sabClass = detectedClass || "I";
    const fields = data.patient || {};
    const patient = emptyPerson({
      name: fields.patient_name || "", gender_age: fields.gender_age || "",
      hospital_mr_no: fields.hospital_mr_no || "NA", specimen: fields.specimen || "Serum",
      hospital_clinic: fields.hospital_clinic || "", pin: fields.pin || "",
      sample_number: fields.sample_number || "", collection_date: fields.collection_date || "",
      receipt_date: fields.receipt_date || "", report_date: fields.report_date || "",
    });
    patient.comments = "";
    if (data.pra_pct != null) {
      const sentence = sabPraSentence(String(data.pra_pct), sabClass);
      patient.remarks = sentence;
      patient.comments = sentence;
    }
    const newCase = {
      report_type: sabClass === "II" ? "sab_class2" : "sab_class1",
      nabl: checked(document.getElementById("globalNablChk")),
      with_logo: state.withLogo,
      signature_stamp: checked(document.getElementById("globalStampChk")),
      include_gsheet_link: state.withSheetLink,
      patient, donors: [], rpl_reference: {},
      sab_alleles: data.alleles || [],
      sab_chart_bytes: data.chart_bytes || null,
      sab_class: sabClass,
    };

    if (state.bulkCases.length > 0) {
      const sabPin = ((data.patient || {}).pin || "").trim();
      const sabSample = ((data.patient || {}).sample_number || "").trim();
      let matchIdx = -1;
      if (sabPin || sabSample) {
        matchIdx = state.bulkCases.findIndex(c => {
          const p = c.patient || {};
          const ePin = (p.pin || "").trim();
          const eSample = (p.sample_number || "").trim();
          return (sabPin && ePin && ePin === sabPin) || (sabSample && eSample && eSample === sabSample);
        });
      }
      if (matchIdx >= 0) {
        const existing = state.bulkCases[matchIdx];
        if (detectedClass) {
          existing.report_type = newCase.report_type;
          existing.sab_class = newCase.sab_class;
        }
        existing.sab_alleles = newCase.sab_alleles;
        existing.sab_chart_bytes = newCase.sab_chart_bytes;
        if (patient.remarks) existing.patient.remarks = patient.remarks;
        if (patient.comments) existing.patient.comments = patient.comments;
        renderBulkList();
        selectBulkCase(matchIdx);
        statusEl.textContent = "Merged into patient: " + fileName;
        showToast(detectedClass
          ? "SAB data merged into existing patient."
          : "SAB data merged — couldn't detect Class from this file, so the patient's existing SAB Class was kept.", "success");
      } else {
        const newIdx = state.bulkCases.length;
        state.bulkCases.push(newCase);
        state.bulkSelected.add(newIdx);
        renderBulkList();
        selectBulkCase(newIdx);
        statusEl.textContent = "Imported: " + fileName;
        showToast(detectedClass
          ? "SAB case added to bulk list."
          : "SAB case added as Class I — couldn't detect Class from this file. Check the SAB Class dropdown.", "success");
      }
    } else {
      state.bulkCases = [newCase];
      state.bulkSelected = new Set([0]);
      state.bulkCurrentIndex = -1;
      renderBulkList();
      selectBulkCase(0);
      statusEl.textContent = "Imported: " + fileName;
      showToast("SAB case loaded into bulk list.", "success");
    }
  } catch (e) {
    statusEl.textContent = "";
    showToast("SAB import error: " + e.message, "error");
  } finally {
    sabFileInput.value = "";
  }
}

async function parseBulkExcel() {
  const fi = document.getElementById("bulkFileInput");
  const ri = document.getElementById("bulkResultFileInput");
  if (!fi.files.length) { showToast("Please select an Excel/CSV file first.", "error"); return; }
  const nabl = checked(document.getElementById("globalNablChk"));
  const fd = new FormData();
  fd.append("nabl", nabl);
  let url;
  if (ri.files.length) {
    fd.append("patient_file", fi.files[0]);
    fd.append("result_file", ri.files[0]);
    url = "/hla/parse-patient-result-csv";
  } else {
    fd.append("file", fi.files[0]);
    url = "/hla/parse-excel";
  }
  try {
    showToast(ri.files.length ? "Cross-matching Patient List with Result CSV…" : "Parsing Excel file…");
    const r = await fetch(url, { method: "POST", body: fd });
    if (!r.ok) throw await uploadError(r, fi);
    const data = await r.json();
    state.bulkCases = data.cases || [];
    state.bulkSelected = new Set(state.bulkCases.map((_, i) => i));
    state.bulkCurrentIndex = -1;
    renderBulkList();
    showToast(`Parsed ${state.bulkCases.length} case(s).`, "success");
  } catch (e) {
    showToast("Parse error — see details below.", "error");
    const listEl = document.getElementById("bulkCaseList");
    listEl.innerHTML = "";
    listEl.appendChild(el("div", { style: "padding:14px; font-size:11.5px; color:var(--danger); line-height:1.5;" }, [
      el("i", { class: "fas fa-exclamation-triangle", style: "margin-right:6px;" }),
      e.message,
    ]));
  }
}

let _draggedBulkPatient = null;

function _setupBulkDonorDrop(target, onDrop) {
  target.classList.add("bulk-drop-target");
  target.addEventListener("dragover", (e) => { e.preventDefault(); target.classList.add("drag-over"); });
  target.addEventListener("dragleave", () => target.classList.remove("drag-over"));
  target.addEventListener("drop", (e) => {
    e.preventDefault();
    target.classList.remove("drag-over");
    if (_draggedBulkPatient) onDrop(_draggedBulkPatient);
  });
}

function renderBulkList() {
  updateBulkSelectedCount();
  const listEl = document.getElementById("bulkCaseList");
  listEl.innerHTML = "";
  if (!state.bulkCases.length) {
    listEl.innerHTML = '<div class="preview-placeholder" style="padding:20px;">No cases loaded yet.</div>';
    return;
  }
  const q = (document.getElementById("bulkSearchBox").value || "").toLowerCase();
  state.bulkCases.forEach((c, i) => {
    const patName = (c.patient && c.patient.name) || "Unnamed";
    const donors = c.donors || [];
    const donorNames = donors.map(d => d.name).filter(Boolean);
    const displayName = donorNames.length ? patName + " + " + donorNames.join(" + ") : patName;
    if (q && !displayName.toLowerCase().includes(q)) return;
    const chk = document.createElement("input");
    chk.type = "checkbox";
    chk.checked = state.bulkSelected.has(i);
    chk.addEventListener("click", (e) => { e.stopPropagation(); toggleBulkSelect(i, e.target.checked); });
    const color = rtypeColor(c.report_type);
    const dot = el("span", {
      class: "ci-dot", title: RTYPE_TO_TEMPLATE_NAME[c.report_type] || c.report_type,
      style: `background:${color};`,
    });
    const item = el("div", {
      class: "case-item" + (i === state.bulkCurrentIndex ? " selected" : ""),
      style: `border-left: 3px solid ${color}; background: ${color}14;`,
      draggable: "true",
      onclick: () => selectBulkCase(i),
    }, [
      chk,
      dot,
      el("span", { class: "ci-name" }, displayName),
    ]);
    item.addEventListener("dragstart", (e) => {
      _draggedBulkPatient = (c.patient && { ...c.patient }) || null;
      item.classList.add("dragging");
      e.dataTransfer.effectAllowed = "copy";
      e.dataTransfer.setData("text/plain", patName);
    });
    item.addEventListener("dragend", () => {
      item.classList.remove("dragging");
      _draggedBulkPatient = null;
    });
    listEl.appendChild(item);
  });
}

// Fields the Couple Analysis report prints once for the couple, taken from the
// case's Patient Information card (never the spouse card). Collection and
// receipt dates are per person and stay editable on both cards.
const COUPLE_SHARED_FIELDS = ["diagnosis", "hospital_clinic", "referred_by", "specimen",
  "report_date"];

// "F / 43", "Female /37 years", "36 years/female" -> "F" | "M" | ""
function _genderOf(person) {
  const rel = String((person && person.relationship) || "").trim().toLowerCase();
  if (rel === "wife") return "F";
  if (rel === "husband") return "M";
  const toks = String((person && person.gender_age) || "").toLowerCase().split(/[\s\/,]+/);
  if (toks.some(t => t === "f" || t === "female")) return "F";
  if (toks.some(t => t === "m" || t === "male")) return "M";
  return "";
}

// Patient-list CSVs carry one row per person with nothing linking spouses, so
// the wife and husband arrive as two single-person cases. Merge the two ticked
// cases into one Couple Analysis case: wife as the patient, husband as donor.
function pairSelectedAsCouple() {
  const idxs = Array.from(state.bulkSelected).sort((a, b) => a - b);
  if (idxs.length !== 2) {
    showToast("Tick exactly two patients (the wife and the husband) to pair them.", "error");
    return;
  }
  const [c1, c2] = idxs.map(i => state.bulkCases[i]);
  if ((c1.donors || []).length || (c2.donors || []).length) {
    showToast("One of the selected cases already has a spouse/donor. Pair two single-person cases.", "error");
    return;
  }
  const g1 = _genderOf(c1.patient), g2 = _genderOf(c2.patient);
  if (g1 && g1 === g2) {
    showToast("Both selected patients have the same gender. Check the Gender / Age field.", "error");
    return;
  }
  const [wifeCase, husbandCase] = (g1 === "M" || g2 === "F") ? [c2, c1] : [c1, c2];
  const wife = { ...wifeCase.patient, relationship: wifeCase.patient.relationship || "Wife" };
  const husband = { ...husbandCase.patient, relationship: husbandCase.patient.relationship || "Husband" };
  // Couple-level fields print once and are read from the wife's card only;
  // fill any she is missing from the husband's record.
  COUPLE_SHARED_FIELDS.forEach(k => { if (!String(wife[k] || "").trim() && husband[k]) wife[k] = husband[k]; });

  const merged = { ...wifeCase, report_type: "couple_analysis", patient: wife, donors: [husband], rpl_reference: {} };

  // Rebuild the list (merged case takes the first slot) and remap selection.
  const [a, b] = idxs;
  const newCases = [], oldToNew = {};
  state.bulkCases.forEach((c, i) => {
    if (i === b) return;
    oldToNew[i] = newCases.length;
    newCases.push(i === a ? merged : c);
  });
  state.bulkCases = newCases;
  state.bulkSelected = new Set([oldToNew[a]]);
  state.bulkCurrentIndex = -1;
  renderBulkList();
  selectBulkCase(oldToNew[a]);
  showToast(`Paired ${wife.name || "wife"} + ${husband.name || "husband"} as a Couple Analysis case.`, "success");
}

function toggleBulkSelect(i, isChecked) {
  if (isChecked) state.bulkSelected.add(i); else state.bulkSelected.delete(i);
  updateBulkSelectedCount();
}

function selectBulkCase(i) {
  state.bulkCurrentIndex = i;
  const c = state.bulkCases[i];
  const tplName = c && RTYPE_TO_TEMPLATE_NAME[c.report_type];
  if (tplName) {
    document.getElementById("templateSelect").value = tplName;
  }
  renderBulkList();
  renderBulkEditor(i);
  previewBulkCase(i);
}


function _bulkRefreshRow(editCol, i) {
  
}

function _buildBulkPatientCard(p, patFields, onChange) {
  const card = el("div", { class: "card" }, [el("h3", {}, "Patient Information")]);
  const grid = el("div", { class: "field-grid" });
  patFields.forEach(([key, label]) => {
    const pk = key === "patient_name" ? "name" : key;
    const input = el("input", { type: "text", value: p[pk] || "" });
    input.addEventListener("input", () => { p[pk] = input.value; if (onChange) onChange(); });
    grid.appendChild(el("div", { class: "field" }, [el("label", {}, label), input]));
  });
  card.appendChild(grid);
  return card;
}


function renderBulkCrossmatchEditor(editCol, c, i) {
  const p = c.patient || {};
  const d = (c.donors || [])[0] || {};
  const refresh = () => scheduleBulkPreview(i);
  const PAT_X = [["patient_name", "Patient Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["diagnosis", "Diagnosis"], ["hospital_clinic", "Hospital/Clinic"],
  ["sample_type", "Sample Type"], ["collection_date", "Collection Date"],
  ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]];
  const isFert = c.report_type === "dsa_fertility";
  if (isFert) PAT_X.splice(1, 0, ["referred_by", "Doctor Name"]);
  const patCard = _buildBulkPatientCard(p, PAT_X, refresh);
  if (!isFert) patCard.appendChild(buildPhotoUploadField("Patient Photo",
    b64 => { p.photo_bytes = b64; refresh(); }, p.photo_bytes || null));
  editCol.appendChild(patCard);

  const xRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Additional Comments")]);
  const xRemarksTA = el("textarea", { value: p.remarks || "" });
  xRemarksTA.value = p.remarks || "";
  xRemarksTA.addEventListener("input", () => { p.remarks = xRemarksTA.value; refresh(); });
  const xCommentsTA = el("textarea", {});
  xCommentsTA.value = p.comments || "";
  xCommentsTA.addEventListener("input", () => { p.comments = xCommentsTA.value; refresh(); });
  xRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), xRemarksTA]),
    el("div", { class: "field full" }, [el("label", {},
      isFert ? "Comments (auto-filled from risk levels - editable)" : "Additional Comments"), xCommentsTA]),
  ]));
  editCol.appendChild(xRemCard);

  const donCard = el("div", { class: "card" }, [el("h3", {}, "Donor")]);
  const donGrid = el("div", { class: "field-grid" });
  [["name", "Donor Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["relationship", "Relationship"],
  ["sample_type", "Sample Type"], ["collection_date", "Collection Date"],
  ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]].forEach(([k, l]) => {
    const inp = el("input", { type: "text", value: d[k] || "" });
    inp.addEventListener("input", () => { d[k] = inp.value; refresh(); });
    donGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
  });
  donCard.appendChild(donGrid);
  const donRemarksTA = el("textarea", { value: d.remarks || "" });
  donRemarksTA.addEventListener("input", () => { d.remarks = donRemarksTA.value; refresh(); });
  donCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Donor Remarks"), donRemarksTA]),
  ]));
  if (!isFert) donCard.appendChild(buildPhotoUploadField("Donor Photo",
    b64 => { d.photo_bytes = b64; refresh(); }, d.photo_bytes || null));
  editCol.appendChild(donCard);

  const resCard = el("div", { class: "card" }, [el("h3", {}, "Results")]);
  const resGrid = el("div", { class: "field-grid" });
  if (c.report_type === "cdc_crossmatch") {
    const r = c.cdc_results || {};
    [["t_cell","T-Cell Result"],["b_cell","B-Cell Result"]].forEach(([k,l]) => {
      const sel = el("select", {}, [
        el("option", { value: "Negative" }, "Negative"),
        el("option", { value: "Doubtful" }, "Doubtful"),
        el("option", { value: "Weak Positive" }, "Weak Positive"),
        el("option", { value: "Positive" }, "Positive"),
        el("option", { value: "Strong Positive" }, "Strong Positive"),
      ]);
      sel.value = r[k] || "Negative";
      sel.addEventListener("change", () => { r[k] = sel.value; c.cdc_results = r; refresh(); });
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), sel]));
    });
    [["t_with_dtt","T Dead Cell %"],["b_with_dtt","B Dead Cell %"]].forEach(([k,l]) => {
      const inp = el("input",{type:"text",placeholder:"<10% Dead cells",value:r[k]||""});
      inp.addEventListener("input",()=>{
        r[k]=inp.value; r[k.replace("with","without")]=inp.value;
        c.cdc_results=r; refresh();
      });
      resGrid.appendChild(el("div",{class:"field"},[el("label",{},l),inp]));
    });
  } else if (isFert) {
    const r = c.dsa_results || (c.dsa_results = {});
    buildDsaFertilityResultFields(resGrid, r, () => { refresh(); }, true,
      { ta: xCommentsTA, set: v => { p.comments = v; } });
  } else if (c.report_type === "dsa_crossmatch") {
    const r = c.dsa_results || {};
    [["class1_result", "Class I Result"], ["class1_mfi", "Class I MFI"], ["class1_cutoff", "Class I Cutoff"],
    ["class2_result", "Class II Result"], ["class2_mfi", "Class II MFI"], ["class2_cutoff", "Class II Cutoff"]].forEach(([k, l]) => {
      const inp = el("input", { type: "text", value: r[k] || "" });
      inp.addEventListener("input", () => { r[k] = inp.value; c.dsa_results = r; refresh(); });
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
    });
  } else {
    const r = c.flow_results || {};
    const tInterpInp = el("input",{type:"text",value:r.t_interpretation||""});
    const bInterpInp = el("input",{type:"text",value:r.b_interpretation||""});
    const tMcsInp = el("input",{type:"text",value:r.t_mcs||""});
    const bMcsInp = el("input",{type:"text",value:r.b_mcs||""});
    tMcsInp.addEventListener("input",()=>{
      r.t_mcs = tMcsInp.value;
      const auto = _flowInterpFromMcs(tMcsInp.value, 45, 60);
      if (auto && (tInterpInp.value === "" || tInterpInp.value === r._tAuto)) { tInterpInp.value = auto; r._tAuto = auto; }
      r.t_interpretation = tInterpInp.value;
      c.flow_results = r; refresh();
    });
    tInterpInp.addEventListener("input",()=>{ r.t_interpretation = tInterpInp.value; c.flow_results = r; refresh(); });
    bMcsInp.addEventListener("input",()=>{
      r.b_mcs = bMcsInp.value;
      const auto = _flowInterpFromMcs(bMcsInp.value, 86, 116);
      if (auto && (bInterpInp.value === "" || bInterpInp.value === r._bAuto)) { bInterpInp.value = auto; r._bAuto = auto; }
      r.b_interpretation = bInterpInp.value;
      c.flow_results = r; refresh();
    });
    bInterpInp.addEventListener("input",()=>{ r.b_interpretation = bInterpInp.value; c.flow_results = r; refresh(); });
    resGrid.appendChild(el("div",{class:"field"},[el("label",{},"T-Cells MCS"),tMcsInp]));
    resGrid.appendChild(el("div",{class:"field"},[el("label",{},"T-Cells Interpretation"),tInterpInp]));
    resGrid.appendChild(el("div",{class:"field"},[el("label",{},"B-Cells MCS"),bMcsInp]));
    resGrid.appendChild(el("div",{class:"field"},[el("label",{},"B-Cells Interpretation"),bInterpInp]));
    c.flow_results = r;
  }
  resCard.appendChild(resGrid);
  editCol.appendChild(resCard);
  _bulkRefreshRow(editCol, i);
}


function renderBulkLuminexEditor(editCol, c, i) {
  const p = c.patient || {};
  const don = (c.donors || [])[0] || {};
  const refresh = () => scheduleBulkPreview(i);
  const PAT_LX = [["patient_name", "Patient Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["diagnosis", "Diagnosis"], ["hospital_clinic", "Hospital/Clinic"],
  ["relation", "Relation"], ["sample_type", "Sample Type"], ["collection_date", "Collection Date"],
  ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]];
  const patCard = _buildBulkPatientCard(p, PAT_LX, refresh);
  patCard.appendChild(buildPhotoUploadField("Patient Photo",
    b64 => { c.luminex_pat_photo = b64; refresh(); }, c.luminex_pat_photo || null));
  editCol.appendChild(patCard);

  if (p.hla) {
    const ph = el("div", { class: "card" }, [el("h3", {}, "Patient HLA")]);
    const phGrid = el("div", { class: "allele-grid" });
    HLA_LOCI.forEach(locus => {
      if (locus === "DRB3") {
        const pair = mergeDrb345ForDisplay(p.hla);
        const a1 = el("input", { type: "text", value: pair[0] || "" });
        const a2 = el("input", { type: "text", value: pair[1] || "" });
        a1.addEventListener("input", () => { p.hla["DRB3"] = [a1.value, a2.value]; refresh(); });
        a2.addEventListener("input", () => { p.hla["DRB3"] = [a1.value, a2.value]; refresh(); });
        phGrid.appendChild(el("div", { class: "allele-row" }, [el("span", { class: "locus-lbl" }, "DRB3/4/5"), a1, a2]));
      } else {
        const pair = p.hla[locus] || ["", ""];
        const a1 = el("input", { type: "text", value: pair[0] || "" });
        const a2 = el("input", { type: "text", value: pair[1] || "" });
        a1.addEventListener("input", () => { p.hla[locus] = [a1.value, a2.value]; refresh(); });
        a2.addEventListener("input", () => { p.hla[locus] = [a1.value, a2.value]; refresh(); });
        phGrid.appendChild(el("div", { class: "allele-row" }, [el("span", { class: "locus-lbl" }, HLA_LOCUS_LABELS[locus] || locus), a1, a2]));
      }
    });
    ph.appendChild(phGrid);
    editCol.appendChild(ph);
  }

  const donCard = el("div", { class: "card" }, [el("h3", {}, "Donor")]);
  const donGrid = el("div", { class: "field-grid" });
  [["name", "Donor Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["relation", "Relation"],
  ["sample_type", "Sample Type"], ["collection_date", "Collection Date"]].forEach(([k, l]) => {
    const inp = el("input", { type: "text", value: don[k] || "" });
    inp.addEventListener("input", () => { don[k] = inp.value; refresh(); });
    donGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
  });
  donCard.appendChild(donGrid);
  donCard.appendChild(buildPhotoUploadField("Donor Photo",
    b64 => { c.luminex_don_photo = b64; refresh(); }, c.luminex_don_photo || null));
  editCol.appendChild(donCard);

  if (don.hla) {
    const dh = el("div", { class: "card" }, [el("h3", {}, "Donor HLA")]);
    const dhGrid = el("div", { class: "allele-grid" });
    HLA_LOCI.forEach(locus => {
      if (locus === "DRB3") {
        const pair = mergeDrb345ForDisplay(don.hla);
        const a1 = el("input", { type: "text", value: pair[0] || "" });
        const a2 = el("input", { type: "text", value: pair[1] || "" });
        a1.addEventListener("input", () => { don.hla["DRB3"] = [a1.value, a2.value]; refresh(); });
        a2.addEventListener("input", () => { don.hla["DRB3"] = [a1.value, a2.value]; refresh(); });
        dhGrid.appendChild(el("div", { class: "allele-row" }, [el("span", { class: "locus-lbl" }, "DRB3/4/5"), a1, a2]));
      } else {
        const pair = don.hla[locus] || ["", ""];
        const a1 = el("input", { type: "text", value: pair[0] || "" });
        const a2 = el("input", { type: "text", value: pair[1] || "" });
        a1.addEventListener("input", () => { don.hla[locus] = [a1.value, a2.value]; refresh(); });
        a2.addEventListener("input", () => { don.hla[locus] = [a1.value, a2.value]; refresh(); });
        dhGrid.appendChild(el("div", { class: "allele-row" }, [el("span", { class: "locus-lbl" }, HLA_LOCUS_LABELS[locus] || locus), a1, a2]));
      }
    });
    dh.appendChild(dhGrid);
    editCol.appendChild(dh);
  }

  const interpCard = el("div", { class: "card" }, [el("h3", {}, "Interpretation")]);
  const matchScoreTA = el("input", { type: "text", placeholder: "e.g. 6 of 12 at High Resolution", value: c.luminex_match_score || "" });
  
  function _lxBulkAutoInterp() {
    const _pn = (p.name || "").trim() || "—";
    const _dn = ((c.donors && c.donors[0]?.name) || "").trim() || "—";
    const _ms = matchScoreTA.value.trim();
    return _ms ? `The Patient (${_pn}) had showed about ${_ms} match with the Donor (${_dn}).` : "";
  }
  let _lxBulkLastAuto = c.luminex_interpretation || _lxBulkAutoInterp();
  if (!c.luminex_interpretation) c.luminex_interpretation = _lxBulkLastAuto;
  const interpTA = el("textarea", {});
  interpTA.value = c.luminex_interpretation;
  matchScoreTA.addEventListener("input", () => {
    c.luminex_match_score = matchScoreTA.value;
    const auto = _lxBulkAutoInterp();
    if (interpTA.value === _lxBulkLastAuto) { interpTA.value = auto; c.luminex_interpretation = auto; _lxBulkLastAuto = auto; }
    refresh();
  });
  interpTA.addEventListener("input", () => { c.luminex_interpretation = interpTA.value; refresh(); });
  interpCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "MATCH SCORE"), matchScoreTA]),
    el("div", { class: "field full" }, [el("label", {}, "INTERPRETATION"), interpTA]),
  ]));
  editCol.appendChild(interpCard);

  const lxRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const lxRemarksTA = el("textarea", { value: p.remarks || "" });
  lxRemarksTA.value = p.remarks || "";
  lxRemarksTA.addEventListener("input", () => { p.remarks = lxRemarksTA.value; refresh(); });
  const lxDonorRemarksTA = el("textarea", { value: don.remarks || "" });
  lxDonorRemarksTA.addEventListener("input", () => { don.remarks = lxDonorRemarksTA.value; refresh(); });
  const lxCommentsTA = el("textarea", {});
  lxCommentsTA.value = p.comments || "";
  lxCommentsTA.addEventListener("input", () => { p.comments = lxCommentsTA.value; refresh(); });
  lxRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), lxRemarksTA]),
    el("div", { class: "field full" }, [el("label", {}, "Donor Remarks"), lxDonorRemarksTA]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), lxCommentsTA]),
  ]));
  editCol.appendChild(lxRemCard);
  _bulkRefreshRow(editCol, i);
}


function renderBulkKirEditor(editCol, c, i) {
  const p = c.patient || {};
  const refresh = () => scheduleBulkPreview(i);
  const PAT_KIR = [["patient_name", "Patient Name"], ["gender_age", "Gender / Age"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["hospital_mr_no", "Hospital MR No"],
  ["specimen", "Specimen"], ["hospital_clinic", "Hospital/Clinic"],
  ...(c.report_type === "kir_genotyping_v2" ? [["referred_by", "Referring Clinician"]] : []),
  ["collection_date", "Collection Date"], ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]];
  editCol.appendChild(_buildBulkPatientCard(p, PAT_KIR, refresh));

  const geneCard = el("div", { class: "card" }, [el("h3", {}, "KIR Genes")]);
  const geneGrid = el("div", { class: "field-grid cols-3" });
  const genes = c.kir_genes || {};
  KIR_GENES.forEach(g => {
    const sel = el("select", {}, [el("option",{value:"-"},"-"),el("option",{value:"+"},"+")]);
    sel.value = _normalizeKirGeneVal(genes[g]) || "-";
    sel.addEventListener("change", () => { genes[g] = sel.value; c.kir_genes = genes; refresh(); });
    geneGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "KIR" + g), sel]));
  });
  geneCard.appendChild(geneGrid);
  editCol.appendChild(geneCard);

  const gtCard = el("div", { class: "card" }, [el("h3", {}, "Genotype / Interpretation")]);
  const gtGrid = el("div", { class: "field-grid" });
  const gtSel = el("select", {}, [
    el("option", { value: "Auto" }, "Auto"), el("option", { value: "AA" }, "AA"),
    el("option", { value: "AB" }, "AB"), el("option", { value: "BB" }, "BB"),
  ]);
  gtSel.value = c.kir_genotype_override || "Auto";
  gtSel.addEventListener("change", () => { c.kir_genotype_override = gtSel.value; refresh(); });
  gtGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "Genotype"), gtSel]));
  const interpTA = el("textarea", {});
  interpTA.value = c.kir_interpretation || "";
  interpTA.addEventListener("input", () => { c.kir_interpretation = interpTA.value; refresh(); });
  gtGrid.appendChild(el("div", { class: "field full" }, [el("label", {}, "Interpretation"), interpTA]));
  gtCard.appendChild(gtGrid);
  editCol.appendChild(gtCard);

  if (c.report_type === "kir_genotyping_v2") {
    const v2 = _buildKirV2Card(() => {
      c.kir_cen_override = v2.inputs.cen.value;
      c.kir_tel_override = v2.inputs.tel.value;
      c.kir_clinical = v2.inputs.clinical.value.trim();
      c.kir_methodology = v2.inputs.methodology.value.trim();
      refresh();
    });
    _setKirV2Inputs(v2.inputs, c);
    editCol.appendChild(v2.card);
  }

  const kirRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const kirRemarksTA = el("textarea", { value: p.remarks || "" });
  kirRemarksTA.value = p.remarks || "";
  kirRemarksTA.addEventListener("input", () => { p.remarks = kirRemarksTA.value; refresh(); });
  const kirCommentsTA = el("textarea", {});
  kirCommentsTA.value = p.comments || "";
  kirCommentsTA.addEventListener("input", () => { p.comments = kirCommentsTA.value; refresh(); });
  kirRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), kirRemarksTA]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), kirCommentsTA]),
  ]));
  editCol.appendChild(kirRemCard);
  _bulkRefreshRow(editCol, i);
}


function renderBulkPraEditor(editCol, c, i) {
  const p = c.patient || {};
  const refresh = () => scheduleBulkPreview(i);
  const PAT_PRA = [["patient_name", "Patient Name"], ["gender", "Gender"], ["age", "Age"],
  ["specimen", "Specimen"], ["hospital_clinic", "Hospital/Clinic"], ["pin", "PIN"],
  ["sample_number", "Sample Number"], ["collection_date", "Collection Date"],
  ["receipt_date", "Receipt Date"], ["report_date", "Report Date"]];
  editCol.appendChild(_buildBulkPatientCard(p, PAT_PRA, refresh));

  const resCard = el("div", { class: "card" }, [el("h3", {}, "PRA Result")]);
  const resGrid = el("div", { class: "field-grid" });
  if (c.report_type === "mixed_pra") {
    [["pra_percentage_1", "% PRA Class I"], ["pra_result_1", "Result Class I"],
    ["pra_percentage_2", "% PRA Class II"], ["pra_result_2", "Result Class II"]].forEach(([k, l]) => {
      const inp = el("input", { type: "text", value: c[k] || "" });
      inp.addEventListener("input", () => { c[k] = inp.value; refresh(); });
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
    });
  } else {
    [["pra_percentage", "% PRA"], ["pra_result", "Result"]].forEach(([k, l]) => {
      const inp = el("input", { type: "text", value: c[k] || "" });
      inp.addEventListener("input", () => { c[k] = inp.value; refresh(); });
      resGrid.appendChild(el("div", { class: "field" }, [el("label", {}, l), inp]));
    });
  }
  resCard.appendChild(resGrid);
  editCol.appendChild(resCard);

  const praRemCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const praRemarksTA = el("textarea", { value: p.remarks || "" });
  praRemarksTA.value = p.remarks || "";
  praRemarksTA.addEventListener("input", () => { p.remarks = praRemarksTA.value; refresh(); });
  const praCommentsTA = el("textarea", {});
  praCommentsTA.value = p.comments || "";
  praCommentsTA.addEventListener("input", () => { p.comments = praCommentsTA.value; refresh(); });
  praRemCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), praRemarksTA]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), praCommentsTA]),
  ]));
  editCol.appendChild(praRemCard);
  _bulkRefreshRow(editCol, i);
}


const SINGLE_LOCUS_LOCI = ["A", "B", "C", "DRB1", "DRB3", "DRB4", "DRB5", "DQA1", "DQB1", "DPA1", "DPB1"];

function renderBulkSingleLocusEditor(editCol, c, i) {
  const p = c.patient || {};
  const refresh = () => scheduleBulkPreview(i);
  const PAT_SL = [["patient_name","Patient Name"],["gender_age","Gender / Age"],["hospital_mr_no","Hospital MR No."],
    ["diagnosis","Diagnosis"],["referred_by","Referred By"],["hospital_clinic","Hospital/Clinic"],
    ["pin","PIN"],["sample_number","Sample Number"],["specimen","Specimen"],
    ["collection_date","Collection Date"],["receipt_date","Receipt Date"],["report_date","Report Date"]];
  editCol.appendChild(_buildBulkPatientCard(p, PAT_SL, refresh));

  const slCard = el("div", { class: "card" }, [el("h3", {}, "Single Locus Result")]);
  const slGrid = el("div", { class: "field-grid" });

  const locusSel = el("select", {}, SINGLE_LOCUS_LOCI.map(l => el("option", { value: l }, l)));
  locusSel.value = c.locus || "C";
  locusSel.addEventListener("change", () => { c.locus = locusSel.value; refresh(); });
  slGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "Locus"), locusSel]));

  const a1 = el("input", { type: "text", value: c.sl_allele1 || "" });
  a1.addEventListener("input", () => { c.sl_allele1 = a1.value; refresh(); });
  slGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "Allele 1"), a1]));

  const a2 = el("input", { type: "text", value: c.sl_allele2 || "" });
  a2.addEventListener("input", () => { c.sl_allele2 = a2.value; refresh(); });
  slGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "Allele 2"), a2]));

  const noteInp = el("input", { type: "text", value: c.sl_note || "" });
  noteInp.addEventListener("input", () => { c.sl_note = noteInp.value; refresh(); });
  slGrid.appendChild(el("div", { class: "field" }, [el("label", {}, "Note (optional)"), noteInp]));

  slCard.appendChild(slGrid);
  editCol.appendChild(slCard);

  const remCard = el("div", { class: "card" }, [el("h3", {}, "Remarks")]);
  const remTA = el("textarea", { value: p.remarks || "" });
  remTA.value = p.remarks || "";
  remTA.addEventListener("input", () => { p.remarks = remTA.value; refresh(); });
  remCard.appendChild(el("div", { class: "field full" }, [el("label", {}, "Remarks"), remTA]));
  editCol.appendChild(remCard);

  _bulkRefreshRow(editCol, i);
}

function renderBulkSabEditor(editCol, c, i) {
  const p = c.patient || {};
  const refresh = () => scheduleBulkPreview(i);

  const patCard = el("div", { class: "card" }, [el("h3", {}, "Patient Information")]);
  const patGrid = el("div", { class: "field-grid" });
  const SAB_BULK_FIELDS = [
    ["name", "Patient Name"], ["gender_age", "Gender / Age"], ["hospital_mr_no", "Hospital MR No"],
    ["specimen", "Specimen"], ["hospital_clinic", "Hospital / Clinic"], ["pin", "PIN"],
    ["sample_number", "Sample Number"], ["collection_date", "Collection Date"],
    ["receipt_date", "Receipt Date"], ["report_date", "Report Date"],
  ];
  SAB_BULK_FIELDS.forEach(([key, label]) => {
    const input = el("input", { type: "text", value: p[key] || "" });
    input.addEventListener("input", () => { p[key] = input.value; refresh(); });
    patGrid.appendChild(el("div", { class: "field" }, [el("label", {}, label), input]));
  });
  patCard.appendChild(patGrid);
  editCol.appendChild(patCard);

  const classCard = el("div", { class: "card" }, [el("h3", {}, "SAB Class & % PRA")]);
  const classSelect = el("select", {}, [el("option", { value: "I" }, "I"), el("option", { value: "II" }, "II")]);
  classSelect.value = c.sab_class || "I";
  classSelect.addEventListener("change", () => {
    c.sab_class = classSelect.value;
    c.report_type = classSelect.value === "II" ? "sab_class2" : "sab_class1";
    renderBulkList();
  });
  classCard.appendChild(el("div", { class: "field" }, [el("label", {}, "SAB Class"), classSelect]));
  editCol.appendChild(classCard);

  const remCard = el("div", { class: "card" }, [el("h3", {}, "Remarks / Comments")]);
  const remarksInput = el("textarea", { value: p.remarks || "" });
  remarksInput.value = p.remarks || "";
  remarksInput.addEventListener("input", () => { p.remarks = remarksInput.value; refresh(); });
  const commentsInput = el("textarea", {});
  commentsInput.value = p.comments || "";
  commentsInput.addEventListener("input", () => { p.comments = commentsInput.value; refresh(); });
  remCard.appendChild(el("div", { class: "field-grid" }, [
    el("div", { class: "field full" }, [el("label", {}, "Remarks"), remarksInput]),
    el("div", { class: "field full" }, [el("label", {}, "Comments"), commentsInput]),
  ]));
  editCol.appendChild(remCard);

  const alleleCard = el("div", { class: "card" }, [el("h3", {}, "Allele Data (one per line: Allele,MFI)")]);
  const alleleTextarea = el("textarea", { style: "min-height:140px; font-family:'Inter',sans-serif; font-size:12px;" });
  alleleTextarea.value = (c.sab_alleles || []).map(([a, m]) => `${a},${m}`).join("\n");
  alleleTextarea.addEventListener("input", () => {
    c.sab_alleles = parseSabAlleleTextLocal(alleleTextarea.value);
    refresh();
  });
  alleleCard.appendChild(el("div", { class: "field full" }, [alleleTextarea]));
  editCol.appendChild(alleleCard);

  const chartCard = el("div", { class: "card" }, [el("h3", {}, "Bead Specificity Chart")]);
  const chartStatus = el("span", { style: "font-size:11px; color:var(--text-muted);" },
    c.sab_chart_bytes ? "Chart attached." : "No chart uploaded.");
  const chartFileInput = el("input", { type: "file", accept: "image/*", class: "hidden" });
  const chartBtn = el("button", { class: "btn-sm btn-outline", type: "button", onclick: () => chartFileInput.click() },
    [el("i", { class: "fas fa-upload" }), " Upload Chart Image"]);
  chartFileInput.addEventListener("change", () => {
    if (!chartFileInput.files.length) return;
    const file = chartFileInput.files[0];
    const reader = new FileReader();
    reader.onload = () => {
      c.sab_chart_bytes = reader.result.split(",")[1];
      chartStatus.textContent = "Uploaded: " + file.name;
    };
    reader.readAsDataURL(file);
  });
  chartCard.appendChild(el("div", { style: "display:flex; align-items:center; gap:10px;" }, [chartBtn, chartFileInput, chartStatus]));
  editCol.appendChild(chartCard);
}





function mergeDrb345ForDisplay(hla) {
  for (const k of ["DRB3", "DRB4", "DRB5"]) {
    const v = hla[k];
    if (v && v.some(x => x && String(x).trim())) return v;
  }
  return ["", ""];
}

function splitDrb345ForDisplay(hla) {
  const out = {};
  for (const k of ["DRB3", "DRB4", "DRB5"]) {
    const v = hla[k];
    if (!v || !v.some(x => x && String(x).trim())) continue;
    const a1 = v.find(x => x && String(x).trim()) || "";
    const m = String(a1).trim().match(/^(DRB[345])\*/i);
    out[m ? m[1].toUpperCase() : k] = v;
  }
  return out;
}

function renderBulkEditor(i) {
  const editCol = document.getElementById("bulkEditCol");
  editCol.innerHTML = "";
  const c = state.bulkCases[i];
  if (!c) return;
  applyCurrentNgsKitRelease(c);
  let bulkNgsInterpInput = null;
  let bulkNgsInterpIsAuto = false;

  function refreshBulkNgsAutoInterp() {
    if (!bulkNgsInterpIsAuto) return;
    c.ngs_photo_interpretation = "";
    if (bulkNgsInterpInput) bulkNgsInterpInput.value = _getNgsPhotoCaseAutoInterp(c);
  }

  if (c.report_type === "sab_class1" || c.report_type === "sab_class2") {
    renderBulkSabEditor(editCol, c, i);
    _bulkRefreshRow(editCol, i);
    return;
  }
  if (CROSSMATCH_RTYPES.includes(c.report_type)) {
    renderBulkCrossmatchEditor(editCol, c, i);
    return;
  }
  if (c.report_type === "luminex_typing") {
    renderBulkLuminexEditor(editCol, c, i);
    return;
  }
  if (isKirRtype(c.report_type)) {
    renderBulkKirEditor(editCol, c, i);
    return;
  }
  if (["pra_class1", "pra_class2", "mixed_pra"].includes(c.report_type)) {
    renderBulkPraEditor(editCol, c, i);
    return;
  }
  if (c.report_type === "single_locus") {
    renderBulkSingleLocusEditor(editCol, c, i);
    return;
  }

  const p = c.patient || {};
  const separateDrb = isSeparateDrb(c.report_type);

  function buildHlaGrid(hla) {
    const hgrid = el("div", { class: "allele-grid" });
    function addRow(locus, label, pair) {
      const a1 = el("input", { type: "text", value: pair[0] || "" });
      const a2 = el("input", { type: "text", value: pair[1] || "" });
      a1.addEventListener("input", () => { hla[locus] = [a1.value, a2.value]; scheduleBulkPreview(i); });
      a2.addEventListener("input", () => { hla[locus] = [a1.value, a2.value]; scheduleBulkPreview(i); });
      hgrid.appendChild(el("div", { class: "allele-row" }, [el("span", { class: "locus-lbl" }, label), a1, a2]));
    }
    HLA_LOCI.forEach(locus => {
      if (locus === "DRB3" && separateDrb) {
        const split = splitDrb345ForDisplay(hla);
        addRow("DRB3", "DRB3", split.DRB3 || ["", ""]);
        addRow("DRB4", "DRB4", split.DRB4 || ["", ""]);
        addRow("DRB5", "DRB5", split.DRB5 || ["", ""]);
      } else if (locus === "DRB3") {
        addRow("DRB3", HLA_LOCUS_LABELS.DRB3, mergeDrb345ForDisplay(hla));
      } else {
        addRow(locus, HLA_LOCUS_LABELS[locus] || locus, hla[locus] || ["", ""]);
      }
    });
    return hgrid;
  }

  const card = el("div", { class: "card" }, [el("h3", {}, "Patient Information")]);
  if (c.report_type === "couple_analysis") {
    card.appendChild(el("div", { style: "font-size:11px; color:var(--text-muted); margin:-4px 0 8px;" },
      "Couple Analysis: Diagnosis (Indication), Hospital / Clinic, Specimen and Report Date are taken from this card. Collection and receipt dates are printed separately for each partner."));
  }
  const grid = el("div", { class: "field-grid" });
  const fields = {};
  PAT_FIELDS.forEach(([key, label]) => {
    const pk = key === "patient_name" ? "name" : key;
    const isFullWidth = PAT_FULL_WIDTH_KEYS.has(key);
    const isRemarks = key === "remarks";
    const isHlaCSpecimen = c.report_type === "hla_c" && key === "specimen";
    let input;
    if (isHlaCSpecimen) {
      input = el("select", {}, HLA_C_SPECIMEN_OPTIONS.map(o => el("option", { value: o }, o)));
      input.value = HLA_C_SPECIMEN_OPTIONS.includes(p[pk]) ? p[pk] : HLA_C_SPECIMEN_OPTIONS[0];
    } else if (isRemarks) {
      input = el("textarea", { style: "resize:vertical; min-height:48px;" });
      input.value = p[pk] || "";
    } else {
      input = el("input", { type: "text", value: p[pk] || "" });
      if (pk === "gsheet_url") input.id = "bulk_gsheet_url";
    }
    fields[pk] = input;
    input.addEventListener(isHlaCSpecimen ? "change" : "input", () => { p[pk] = input.value; scheduleBulkPreview(i); });
    grid.appendChild(el("div", { class: "field" + (isFullWidth ? " full" : "") }, [el("label", {}, label), input]));
  });
  card.appendChild(grid);
  if (PHOTO_RTYPES.includes(c.report_type)) {
    const patPhotoKey = c.report_type === "luminex_typing" ? "luminex_pat_photo" : "photo_bytes";
    const existingPat = c.report_type === "luminex_typing" ? (c.luminex_pat_photo || null) : (p.photo_bytes || null);
    card.appendChild(buildPhotoUploadField("Patient Photo", b64 => {
      if (c.report_type === "luminex_typing") c.luminex_pat_photo = b64; else p.photo_bytes = b64;
    }, existingPat));
  }
  editCol.appendChild(card);

  const _hlaRtypes = ["single_hla","single_hla_photo","transplant_donor","ngs_photo","loci11","loci11_photo","loci11_photo_v2","rpl_couple","couple_analysis","single_rpl","hla_c","single_locus","single_luminex"];
  if (p.hla && _hlaRtypes.includes(c.report_type)) {
    const hlaCard = el("div", { class: "card" }, [el("h3", {}, "HLA Results")]);
    hlaCard.appendChild(buildHlaGrid(p.hla));
    editCol.appendChild(hlaCard);
  }

  (c.donors || []).forEach((d, di) => {
    const dCard = el("div", { class: "card" });
    const dHdr = el("div", { style: "display:flex; align-items:center; justify-content:space-between; margin-bottom:6px;" }, [
      el("h3", { style: "margin:0;" }, (c.report_type === "couple_analysis" ? `Husband: ${d.name || ""}` : `Donor ${di + 1}: ${d.name || ""}`)),
    ]);
    if (MULTI_DONOR_RTYPES.includes(c.report_type)) {
      const rmBtn = el("button", {
        class: "btn-sm btn-danger-outline", type: "button",
        onclick: () => { c.donors.splice(di, 1); renderBulkEditor(i); }
      },
        [el("i", { class: "fas fa-times" }), " Remove"]);
      dHdr.appendChild(rmBtn);
    }
    dCard.appendChild(dHdr);
    _setupBulkDonorDrop(dCard, (patient) => {
      d.name = patient.name || d.name;
      d.gender_age = patient.gender_age || d.gender_age;
      d.pin = patient.pin || d.pin;
      d.sample_number = patient.sample_number || d.sample_number;
      d.hospital_clinic = patient.hospital_clinic || d.hospital_clinic;
      d.referred_by = patient.referred_by || d.referred_by;
      d.diagnosis = patient.diagnosis || d.diagnosis;
      d.specimen = patient.specimen || d.specimen;
      d.collection_date = patient.collection_date || d.collection_date;
      d.receipt_date = patient.receipt_date || d.receipt_date;
      d.report_date = patient.report_date || d.report_date;
      if (patient.hla) d.hla = { ...patient.hla };
      // Full (4-field) calls: Couple Analysis prints from these.
      if (patient.hla_full) d.hla_full = JSON.parse(JSON.stringify(patient.hla_full));
      else delete d.hla_full;
      renderBulkEditor(i);
      scheduleBulkPreview(i);
    });
    const dgrid = el("div", { class: "field-grid" });
    
    
    
    const DONOR_BULK_FIELDS = [
      ["name", "Donor Name"], ["gender_age", "Gender / Age"],
      ["relationship", "Relationship"], ["hospital_mr_no", "Hospital MR No."],
      ["diagnosis", "Diagnosis"], ["referred_by", "Referred By"],
      ["hospital_clinic", "Hospital / Clinic"], ["pin", "PIN"],
      ["sample_number", "Sample Number"], ["specimen", "Specimen"],
      ["collection_date", "Collection Date"], ["receipt_date", "Sample Receipt Date"],
      ["report_date", "Report Date"], ["match", "Match (e.g. '6 of 12 at High Resolution')"],
      ["remarks", "Remarks"],
    ];
    DONOR_BULK_FIELDS.forEach(([key, label]) => {
      const isRemarks = key === "remarks";
      const input = isRemarks
        ? el("textarea", { style: "resize:vertical; min-height:48px;" })
        : el("input", { type: "text" });
      input.value = d[key] || "";
      input.addEventListener("input", () => {
        d[key] = input.value;
        if (key === "name" || key === "match") refreshBulkNgsAutoInterp();
        scheduleBulkPreview(i);
      });
      if (c.report_type === "couple_analysis" && COUPLE_SHARED_FIELDS.includes(key)) return;
      dgrid.appendChild(el("div", { class: "field" + (isRemarks ? " full" : "") }, [el("label", {}, label), input]));
    });
    dCard.appendChild(dgrid);
    if (d.hla) {
      dCard.appendChild(buildHlaGrid(d.hla));
    }
    if (PHOTO_RTYPES.includes(c.report_type)) {
      const donPhotoKey = c.report_type === "luminex_typing" ? "luminex_don_photo" : "photo_bytes";
      const existingDon = c.report_type === "luminex_typing" ? (c.luminex_don_photo || null) : (d.photo_bytes || null);
      dCard.appendChild(buildPhotoUploadField("Donor Photo", b64 => {
        if (c.report_type === "luminex_typing") c.luminex_don_photo = b64; else d.photo_bytes = b64;
      }, existingDon));
    }
    editCol.appendChild(dCard);
  });

  if (MULTI_DONOR_RTYPES.includes(c.report_type)) {
    const addDonorBtn = el("button", {
      class: "btn-sm btn-outline", type: "button",
      onclick: () => {
        c.donors = c.donors || [];
        c.donors.push(emptyPerson({ pin: "NA", sample_number: "NA", hla: emptyHla() }));
        renderBulkEditor(i);
      }
    }, [el("i", { class: "fas fa-plus" }), " Add Donor"]);
    const addDonorRow = el("div", { style: "margin:6px 0; padding:10px; border:1px dashed var(--panel-border); display:flex; align-items:center; gap:10px;" }, [
      addDonorBtn,
      el("span", { style: "font-size:11.5px; color:var(--text-muted);" }, "or drag a patient from the list to add as a donor"),
    ]);
    _setupBulkDonorDrop(addDonorRow, (patient) => {
      c.donors = c.donors || [];
      c.donors.push(emptyPerson({
        name: patient.name || "",
        gender_age: patient.gender_age || "",
        pin: patient.pin || "NA",
        sample_number: patient.sample_number || "NA",
        hospital_clinic: patient.hospital_clinic || "",
        referred_by: patient.referred_by || "",
        diagnosis: patient.diagnosis || "",
        specimen: patient.specimen || "",
        collection_date: patient.collection_date || "",
        receipt_date: patient.receipt_date || "",
        report_date: patient.report_date || "",
        hla: patient.hla ? { ...patient.hla } : emptyHla(),
        // Keep the software's full (4-field) calls too -- Couple Analysis and
        // the allele-detail workbook print from these, not the 3-field "hla".
        ...(patient.hla_full ? { hla_full: JSON.parse(JSON.stringify(patient.hla_full)) } : {}),
      }));
      renderBulkEditor(i);
      scheduleBulkPreview(i);
    });
    editCol.appendChild(addDonorRow);
  }

  if (isRplRtype(c.report_type)) {
    const rplRefCard = el("div", { class: "card" }, [el("h3", {}, [el("i", { class: "fas fa-dna" }), c.report_type === "couple_analysis" ? " Couple HLA Summary" : " RPL Reference"])]);
    const hlaCLabel = isCoupleRtype(c.report_type) ? "HLA-C Type (Maternal)" : "HLA-C Type (Maternal/Paternal)";
    const hlaCInput = el("input", { type: "text",
      placeholder: "e.g. C1, C2 (leave blank to auto-detect from HLA-C alleles)",
      value: (c.rpl_reference && c.rpl_reference.hla_c_patient) || "" });
    hlaCInput.addEventListener("input", () => {
      c.rpl_reference = c.rpl_reference || {};
      c.rpl_reference.hla_c_patient = hlaCInput.value.trim();
      scheduleBulkPreview(i);
    });
    const rplFieldRows = [
      el("div", { class: "field full" }, [el("label", {}, hlaCLabel), hlaCInput]),
    ];
    if (isCoupleRtype(c.report_type)) {
      const hlaCDonorInput = el("input", { type: "text",
        placeholder: "e.g. C1, C2 (leave blank to auto-detect from HLA-C alleles)",
        value: (c.rpl_reference && c.rpl_reference.hla_c_donor) || "" });
      hlaCDonorInput.addEventListener("input", () => {
        c.rpl_reference = c.rpl_reference || {};
        c.rpl_reference.hla_c_donor = hlaCDonorInput.value.trim();
        scheduleBulkPreview(i);
      });
      rplFieldRows.push(
        el("div", { class: "field full" }, [el("label", {}, "HLA-C Type (Paternal)"), hlaCDonorInput]),
      );
      const _stripPct = v => (v || "").toString().replace("%", "").trim();
      const _overallStart = _stripPct(c.rpl_reference && (c.rpl_reference.match_pct_override || c.rpl_reference.match_pct));
      const _class2Start  = _stripPct(c.rpl_reference && (c.rpl_reference.class2_pct_override || c.rpl_reference.class2_pct));
      const overallPctInput = el("input", { type: "text",
        placeholder: "Auto-calculated from Match field",
        value: _overallStart });
      overallPctInput.addEventListener("input", () => {
        c.rpl_reference = c.rpl_reference || {};
        c.rpl_reference.match_pct_override = overallPctInput.value.trim();
        scheduleBulkPreview(i);
      });
      const class2PctInput = el("input", { type: "text",
        placeholder: "Auto-calculated from DRB1/DQB1 overlap",
        value: _class2Start });
      class2PctInput.addEventListener("input", () => {
        c.rpl_reference = c.rpl_reference || {};
        c.rpl_reference.class2_pct_override = class2PctInput.value.trim();
        scheduleBulkPreview(i);
      });
      rplFieldRows.push(
        el("div", { class: "field" }, [el("label", {}, "Overall Match % (Optional Override)"), overallPctInput]),
        el("div", { class: "field" }, [el("label", {}, "Class-II Match % (Optional Override)"), class2PctInput]),
      );
    }
    rplRefCard.appendChild(el("div", { class: "field-grid" }, rplFieldRows));
    editCol.appendChild(rplRefCard);
  }

  if (c.report_type === "ngs_photo") {
    const interpCard = el("div", { class: "card" }, [el("h3", {}, "Interpretation")]);
    const interpTA = el("textarea", {});
    bulkNgsInterpInput = interpTA;
    bulkNgsInterpIsAuto = !c.ngs_photo_interpretation || _isNgsPhotoAutoInterp(c.ngs_photo_interpretation, c);
    interpTA.value = bulkNgsInterpIsAuto ? _getNgsPhotoCaseAutoInterp(c) : c.ngs_photo_interpretation;
    if (bulkNgsInterpIsAuto) c.ngs_photo_interpretation = "";
    interpTA.addEventListener("input", () => {
      bulkNgsInterpIsAuto = false;
      c.ngs_photo_interpretation = interpTA.value;
      scheduleBulkPreview(i);
    });
    interpCard.appendChild(el("div", { class: "field full" }, [el("label", {}, "INTERPRETATION (OPTIONAL OVERRIDE)"), interpTA]));
    editCol.appendChild(interpCard);
  }

  if (["single_hla", "single_hla_photo", "transplant_donor", "ngs_photo", "loci11", "loci11_photo", "loci11_photo_v2", "rpl_couple", "couple_analysis", "single_rpl"].includes(c.report_type)) {
    const imgtInput = el("input", { type: "text", placeholder: "e.g. 3.56.0" });
    imgtInput.value = c.imgt_release || "";
    imgtInput.addEventListener("input", () => { c.imgt_release = imgtInput.value; scheduleBulkPreview(i); });

    const methCard = el("div", { class: "card" }, [el("h3", {}, "Methodology")]);
    const methTA = el("textarea", {
      placeholder: "Leave blank to use default (MiniSeq or SurfSeq based on NABL setting)",
      style: "resize:vertical; min-height:60px;"
    });
    methTA.value = c.methodology || "";
    methTA.addEventListener("input", () => { c.methodology = methTA.value; scheduleBulkPreview(i); });
    methCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "METHODOLOGY (OPTIONAL OVERRIDE)"),
      methTA,
    ]));

    const kitCard = el("div", { class: "card" }, [el("h3", {}, "Kit")]);
    const kitSel = el("select", {}, [
      el("option", { value: "" }, "Select kit to auto-fill IMGT Release + Methodology"),
      ...Object.entries(NGS_KITS).map(([key, k]) => el("option", { value: key }, k.label)),
    ]);
    kitSel.value = c.kit || "";
    kitSel.addEventListener("change", () => {
      c.kit = kitSel.value;
      const preset = NGS_KITS[kitSel.value];
      if (preset) {
        c.imgt_release = preset.imgt_release;
        c.methodology = preset.methodology;
        imgtInput.value = preset.imgt_release;
        methTA.value = preset.methodology;
      }
      scheduleBulkPreview(i);
    });
    kitCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "KIT"),
      kitSel,
    ]));
    editCol.appendChild(kitCard);

    const imgtCard = el("div", { class: "card" }, [el("h3", {}, "IMGT/HLA Release")]);
    imgtCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "IMGT/HLA RELEASE"),
      imgtInput,
    ]));
    editCol.appendChild(imgtCard);

    editCol.appendChild(methCard);

    const statusCard = el("div", { class: "card" }, [el("h3", {}, "Typing Status")]);
    const statusSel = el("select", {}, ["Complete", "Incomplete"].map(o => el("option", { value: o }, o)));
    statusSel.value = c.typing_status === "Incomplete" ? "Incomplete" : "Complete";
    statusSel.addEventListener("change", () => { c.typing_status = statusSel.value; scheduleBulkPreview(i); });
    statusCard.appendChild(el("div", { class: "field full" }, [
      el("label", {}, "TYPING STATUS"),
      statusSel,
    ]));
    editCol.appendChild(statusCard);
  }

}

// Donors added before full (4-field) calls were copied across, or saved in an
// older draft, carry only the 3-field "hla". Recover "hla_full" from the
// same person's own case in the list (matched by PIN / sample number / name)
// as long as that case's 3-field alleles still agree with the donor's.
function _restoreDonorHlaFull(c) {
  (c.donors || []).forEach(d => {
    if (!d || (d.hla_full && Object.keys(d.hla_full).length)) return;
    const keyOf = p => [p.pin, p.sample_number, p.name].map(x => String(x || "").trim().toUpperCase());
    const [dp, ds, dn] = keyOf(d);
    const src = (state.bulkCases || []).map(x => x.patient).find(p => {
      if (!p || !p.hla_full || p === c.patient) return false;
      const [pp, ps, pn] = keyOf(p);
      return (dp && dp !== "NA" && dp === pp) || (ds && ds !== "NA" && ds === ps) || (dn && dn === pn);
    });
    if (src && JSON.stringify(src.hla || {}) === JSON.stringify(d.hla || {})) {
      d.hla_full = JSON.parse(JSON.stringify(src.hla_full));
    }
  });
}

async function previewBulkCase(i) {
  const c = state.bulkCases[i];
  if (!c) return;
  _restoreDonorHlaFull(c);
  const statusEl = document.getElementById("bulkPreviewStatus");
  const body = document.getElementById("bulkPreviewBody");
  _pdfTokens["bulk"] = (_pdfTokens["bulk"] || 0) + 1;
  const myTok = _pdfTokens["bulk"];
  
  const previewCase = {
    ...c, with_logo: state.withLogo,
    nabl: checked(document.getElementById("globalNablChk")),
    signature_stamp: checked(document.getElementById("globalStampChk")),
    include_gsheet_link: state.withSheetLink
  };
  try {
    if (statusEl) statusEl.textContent = "Generating...";
    body.innerHTML = '<div class="preview-placeholder" style="padding-top:40px;">Generating preview...</div>';
    const resp = await apiPost("/hla/preview", { case: previewCase });
    if (_pdfTokens["bulk"] !== myTok) return;
    if (!resp.preview_url) throw new Error("No preview URL returned.");
    _syncGsheetUrlFromPreview(c.patient, resp.patient_gsheet_url, "bulk_gsheet_url");
    const pdfResp = await fetch(resp.preview_url + "?t=" + Date.now(), { cache: "no-store" });
    if (!pdfResp.ok) throw new Error("PDF not found (" + pdfResp.status + ")");
    const buf = await pdfResp.arrayBuffer();
    if (_pdfTokens["bulk"] !== myTok) return;
    body.innerHTML = "";
    await renderPdfToCanvas(buf, body, myTok, "bulk");
    if (_pdfTokens["bulk"] === myTok && statusEl) statusEl.textContent = "Updated " + new Date().toLocaleTimeString();
  } catch (e) {
    if (_pdfTokens["bulk"] === myTok) {
      if (statusEl) statusEl.textContent = "Preview error.";
      body.innerHTML = '<div class="preview-placeholder">Preview error.</div>';
    }
  }
}

async function generateBulk(mode) {
  let indices;
  if (mode === "current") {
    indices = state.bulkCurrentIndex >= 0 && state.bulkCases[state.bulkCurrentIndex] ? [state.bulkCurrentIndex] : [];
    if (!indices.length) { showToast("No case is currently open.", "error"); return; }
  } else if (mode === "selected") {
    indices = Array.from(state.bulkSelected);
  } else {
    indices = state.bulkCases.map((_, i) => i);
  }
  if (!indices.length) { showToast("No cases to generate.", "error"); return; }
  const cases = indices.map(i => state.bulkCases[i]);
  cases.forEach(_restoreDonorHlaFull);
  const outputInput = document.getElementById("bulkOutputInput");
  const dirHandle = outputInput && _dirHandles[outputInput.id];
  const outputDir = val(outputInput);
  if (!dirHandle && !outputDir) {
    showToast("Select an output folder before generating.", "error");
    return;
  }
  // Same source as the preview and Single Entry export: the Logo dropdown.
  // (The hidden bulkLogoChk started unticked and was only synced when the
  // dropdown was *changed*, so a default "With Logo" exported without it.)
  const withLogo = state.withLogo;
  const stamp = checked(document.getElementById("globalStampChk"));
  const nabl = checked(document.getElementById("globalNablChk"));

  const progWrap = document.getElementById("bulkProgressWrap");
  const progBar = document.getElementById("bulkProgressBar");
  progWrap.classList.remove("hidden");
  progBar.style.width = "10%";

  try {
    const resp = await apiPost("/hla/generate-bulk", { cases, output_dir: dirHandle ? undefined : (outputDir || undefined), with_logo: withLogo, signature_stamp: stamp, nabl });
    progBar.style.width = "70%";
    if (dirHandle && resp.success && resp.success.length) {
      let written = 0;
      for (const item of resp.success) {
        if (item.download_url) {
          try {
            const pdfResp = await fetch(item.download_url + "?t=" + Date.now(), { cache: "no-store" });
            if (pdfResp.ok) {
              const blob = await pdfResp.blob();
              const fh = await dirHandle.getFileHandle(item.filename, { create: true });
              const writable = await fh.createWritable();
              await writable.write(blob);
              await writable.close();
              written++;
            }
          } catch (_) {  }
        }
      }
      progBar.style.width = "100%";
      showToast(`Saved ${written} of ${resp.success.length} report(s) to folder${resp.failed.length ? ", " + resp.failed.length + " failed" : ""}.`, resp.failed.length ? "error" : "success");
    } else {
      progBar.style.width = "100%";
      showToast(`Generated ${resp.success.length} report(s), ${resp.failed.length} failed.`, resp.failed.length ? "error" : "success");
    }
  } catch (e) {
    showToast("Bulk generation error: " + e.message, "error");
  } finally {
    setTimeout(() => { progWrap.classList.add("hidden"); progBar.style.width = "0%"; }, 1500);
  }
}




async function initSettingsTab() {
  try {
    state.settings = await apiGet("/hla/settings");
  } catch (e) {  }

  document.getElementById("settLogoChk").checked = state.settings.with_logo;
  document.getElementById("settNablChk").checked = state.settings.nabl;
  document.getElementById("settStampChk").checked = state.settings.signature_stamp;

  renderSigCountGrid();
  renderSigTable();

  document.getElementById("sigAddBtn").addEventListener("click", () => {
    state.settings.signatories.push({ name: "New Signatory", title: "Title" });
    renderSigTable();
  });
  document.getElementById("sigResetBtn").addEventListener("click", () => {
    state.settings.signatories = JSON.parse(JSON.stringify(DEFAULT_SIGNATORIES));
    renderSigTable();
  });
  document.getElementById("sigSaveBtn").addEventListener("click", saveAllSettings);
}

function renderSigCountGrid() {
  const grid = document.getElementById("sigCountGrid");
  grid.innerHTML = "";
  REPORT_TEMPLATES.forEach(t => {
    const input = el("input", { type: "number", min: "1", max: "5", value: state.settings.sig_counts[t.report_type] ?? DEFAULT_SIG_COUNTS[t.report_type] ?? 2 });
    input.addEventListener("change", () => { state.settings.sig_counts[t.report_type] = parseInt(input.value, 10) || 2; });
    grid.appendChild(el("div", { class: "sig-count-item" }, [el("span", {}, t.name), input]));
  });
}

function renderSigTable() {
  const tbody = document.getElementById("sigTableBody");
  tbody.innerHTML = "";
  state.settings.signatories.forEach((sig, i) => {
    const nameInput = el("input", { type: "text", value: sig.name });
    nameInput.addEventListener("input", () => { sig.name = nameInput.value; });
    const titleInput = el("input", { type: "text", value: sig.title });
    titleInput.addEventListener("input", () => { sig.title = titleInput.value; });
    const upBtn = el("button", { class: "btn-sm btn-outline", style: "padding:3px 8px;", onclick: () => { if (i > 0) { [state.settings.signatories[i - 1], state.settings.signatories[i]] = [state.settings.signatories[i], state.settings.signatories[i - 1]]; renderSigTable(); } } }, [el("i", { class: "fas fa-arrow-up" })]);
    const dnBtn = el("button", { class: "btn-sm btn-outline", style: "padding:3px 8px;", onclick: () => { if (i < state.settings.signatories.length - 1) { [state.settings.signatories[i + 1], state.settings.signatories[i]] = [state.settings.signatories[i], state.settings.signatories[i + 1]]; renderSigTable(); } } }, [el("i", { class: "fas fa-arrow-down" })]);
    const rmBtn = el("button", { class: "btn-sm btn-danger-outline", style: "padding:3px 8px;", onclick: () => { state.settings.signatories.splice(i, 1); renderSigTable(); } }, [el("i", { class: "fas fa-trash" })]);
    const row = el("tr", {}, [
      el("td", {}, nameInput), el("td", {}, titleInput),
      el("td", {}, [upBtn, dnBtn, rmBtn]),
    ]);
    tbody.appendChild(row);
  });
}

async function saveAllSettings() {
  state.settings.with_logo = checked(document.getElementById("settLogoChk"));
  state.settings.nabl = checked(document.getElementById("settNablChk"));
  state.settings.signature_stamp = checked(document.getElementById("settStampChk"));
  try {
    await apiPost("/hla/settings", state.settings);
    showToast("Settings saved successfully.", "success");
  } catch (e) {
    showToast("Error saving settings.", "error");
  }
}




window.addEventListener("DOMContentLoaded", async () => {
  initTemplateSelect();
  renderManualForm();
  initBulkTab();
  await initSettingsTab();
  document.body.classList.add("loaded");

  document.getElementById("manualRefreshBtn")?.addEventListener("click", refreshManualPreview);
  document.getElementById("bulkRefreshBtn")?.addEventListener("click", () => {
    if (state.bulkCurrentIndex >= 0) previewBulkCase(state.bulkCurrentIndex);
  });

  
  const pdfLib = window['pdfjs-dist/build/pdf'];
  if (pdfLib) pdfLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
});
