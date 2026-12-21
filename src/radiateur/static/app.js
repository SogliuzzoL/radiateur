const $ = (id) => document.getElementById(id);

const MODE_LABELS = {
  present: "Présent",
  away: "Absent",
  sleep: "Sommeil",
  vacation: "Vacances",
};

const REASON_LABELS = {
  startup: "démarrage",
  sensor_fault: "défaut capteur",
  waiting_sensor: "attente capteur",
  vacation: "vacances",
  overheat: "surchauffe",
  max_duration_lock: "durée maximale de chauffe",
  present: "régulation présent",
  away: "régulation absent",
  sleep: "régulation sommeil",
  "pid:present": "PID présent",
  "pid:away": "PID absent",
  "pid:sleep": "PID sommeil",
  "present:at_setpoint": "consigne atteinte",
  "away:at_setpoint": "consigne atteinte",
  "sleep:at_setpoint": "consigne atteinte",
  "present:min_interval": "attente avant rallumage",
  "away:min_interval": "attente avant rallumage",
  "sleep:min_interval": "attente avant rallumage",
};

let currentStatus = null;
let historyHours = 24;
let historyData = [];
let toastTimer = null;

function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.hidden = true;
  }, 2600);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch (_) {
      // ignore non JSON errors
    }
    throw new Error(detail);
  }
  return response.status === 204 ? null : response.json();
}

function formatDateTime(iso) {
  if (!iso) return "--";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("fr-FR", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatShortTime(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

function toLocalInputValue(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}

function formatDuration(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  if (total < 60) return `${total} s`;
  if (total < 3600) {
    const min = Math.floor(total / 60);
    const rem = total % 60;
    return rem ? `${min} min ${rem} s` : `${min} min`;
  }
  const hours = Math.floor(total / 3600);
  const min = Math.round((total % 3600) / 60);
  return min ? `${hours} h ${min} min` : `${hours} h`;
}

function formatSigned(value, digits = 2) {
  const number = Number(value) || 0;
  const text = Math.abs(number).toFixed(digits).replace(".", ",");
  return `${number >= 0 ? "+" : "−"}${text}`;
}

function describeState(status) {
  const temp = status.temperature;
  const setpoint = status.target_setpoint;
  const safety = status.safety || {};
  const controller = status.controller || {};
  const pid = controller.pid || {};
  const tempText =
    temp === null || temp === undefined ? "--" : `${Number(temp).toFixed(1).replace(".", ",")} °C`;
  const setpointText =
    setpoint === null || setpoint === undefined
      ? "--"
      : `${Number(setpoint).toFixed(1).replace(".", ",")} °C`;

  if (safety.sensor_fault) {
    return {
      title: "Radiateur forcé à l'arrêt",
      detail: "Le capteur de température est indisponible. Le chauffage reste coupé par sécurité.",
      tone: "warn",
    };
  }
  if (safety.overheat_lock) {
    return {
      title: "Radiateur coupé par sécurité",
      detail: "La température a dépassé le seuil de surchauffe. Réarme la sécurité après refroidissement.",
      tone: "warn",
    };
  }
  if (safety.max_duration_lock) {
    return {
      title: "Durée maximale de chauffe atteinte",
      detail: "Le radiateur est coupé jusqu'au réarmement manuel de la sécurité.",
      tone: "warn",
    };
  }
  if (status.mode === "vacation") {
    return {
      title: "Mode vacances actif",
      detail: "Le radiateur est coupé jusqu'à la fin des vacances.",
      tone: "off",
    };
  }
  if (setpoint === null || setpoint === undefined) {
    return {
      title: "Aucune consigne active",
      detail: "Le radiateur reste éteint tant qu'aucune consigne n'est appliquée.",
      tone: "off",
    };
  }

  const modePrefix =
    status.mode === "away" ? "Mode absent. " : status.mode === "sleep" ? "Mode sommeil. " : "";

  if (controller.mode === "pid") {
    const duty = Number(pid.duty || 0);
    const dutyPct = Math.round(duty * 100);
    const scheduledDuty = Number(pid.scheduled_duty ?? duty);
    const periodMinutes = Math.max(1, Math.round(Number(pid.period_s || 900) / 60));
    const windowLabel =
      controller.pwm_mode === "sliding"
        ? `fenêtre glissante de ${periodMinutes} min, bande ±${Number(pid.sliding_band_s || 30)} s`
        : `fenêtre fixe de ${periodMinutes} min`;
    if (status.heater_on) {
      const relation =
        Number(pid.error_c || 0) >= 0
          ? `La température (${tempText}) est sous la consigne (${setpointText}).`
          : `La température (${tempText}) est au-dessus de la consigne (${setpointText}), un cycle de chauffe est encore actif.`;
      return {
        title: "Chauffe en cours",
        detail: `${modePrefix}${relation} Le PID demande ${dutyPct} % de puissance (${windowLabel}).`,
        tone: "heat",
      };
    }
    if (scheduledDuty <= 0.0001 || dutyPct === 0) {
      if (Number(pid.error_c || 0) <= 0) {
        return {
          title: "Radiateur éteint, consigne atteinte",
          detail: `${modePrefix}La température (${tempText}) est au-dessus de la consigne (${setpointText}). Le PID demande 0 % de puissance.`,
          tone: "off",
        };
      }
      return {
        title: "Radiateur éteint",
        detail: `${modePrefix}Le PID demande 0 % de puissance pour le moment.`,
        tone: "off",
      };
    }
    return {
      title: "Radiateur en pause dans son cycle",
      detail: `${modePrefix}Le PID demande ${dutyPct} % de puissance, réparti en créneaux ON/OFF sur une ${windowLabel}.`,
      tone: "wait",
    };
  }

  if (status.heater_on) {
    return {
      title: "Chauffe en cours",
      detail: `${modePrefix}Hystérésis : la température (${tempText}) est sous le seuil bas de la consigne (${setpointText}).`,
      tone: "heat",
    };
  }
  return {
    title: "Radiateur éteint",
    detail: `${modePrefix}Hystérésis : la température (${tempText}) a atteint le seuil haut de la consigne (${setpointText}).`,
    tone: "off",
  };
}

function renderStatus(status) {
  currentStatus = status;
  $("last-sync").textContent = `Mis à jour : ${new Date().toLocaleTimeString("fr-FR")}`;
  const state = describeState(status);
  const stateCard = $("state-card");
  stateCard.className = `card state-card state-${state.tone}`;
  $("state-title").textContent = state.title;
  $("state-detail").textContent = state.detail;
  const temp = status.temperature;
  $("temperature").textContent =
    temp === null || temp === undefined ? "--" : Number(temp).toFixed(1);
  $("humidity").textContent =
    status.humidity === null || status.humidity === undefined
      ? "--"
      : Number(status.humidity).toFixed(0);
  const modePill = $("mode-pill");
  modePill.textContent = `Mode : ${MODE_LABELS[status.mode] || status.mode}`;
  modePill.className = `pill mode-${status.mode}`;
  const heaterPill = $("heater-pill");
  heaterPill.textContent = status.heater_on ? "Allumé" : "Éteint";
  heaterPill.className = `pill ${status.heater_on ? "on" : "off"}`;
  $("target-setpoint").textContent =
    status.target_setpoint === null || status.target_setpoint === undefined
      ? "off"
      : Number(status.target_setpoint).toFixed(1);
  const reason = REASON_LABELS[status.reason] || status.reason || "--";
  $("status-detail").textContent = `Régulation : ${reason}`;
  const rf = status.rf_supervision || {};
  let rfText = "RF : --";
  if (rf.command) {
    const cmd = rf.command === "on" ? "ON" : "OFF";
    const delta =
      rf.temperature_delta_c === null || rf.temperature_delta_c === undefined
        ? ""
        : ` · Δ ${formatSigned(rf.temperature_delta_c, 2)} °C`;
    let state = "en vérification";
    if (rf.confirmed === true) state = "confirmé";
    else if (rf.confirmed === false) state = "en attente";
    const retries = rf.retry_count ? ` · ${rf.retry_count} renvois` : "";
    const modelNote = rf.model_false_off_detected ? " · faux positif OFF détecté" : "";
    rfText = `RF ${cmd} : ${state}${delta}${retries}${modelNote}`;
  }
  $("rf-supervision").textContent = rfText;
  const modelTag = $("model-supervision");
  if (
    rf.command === "off" &&
    rf.model_residual_c !== null &&
    rf.model_residual_c !== undefined
  ) {
    modelTag.hidden = false;
    modelTag.textContent =
      `Modèle thermique : attendu ${formatSigned(rf.model_expected_delta_c, 2)} °C` +
      ` · résidu ${formatSigned(rf.model_residual_c, 2)} °C`;
  } else {
    modelTag.hidden = true;
  }
  $("last-reading").textContent = status.last_valid_reading_at
    ? `Dernière lecture : ${formatDateTime(status.last_valid_reading_at)}`
    : "Aucune lecture valide pour le moment";

  const badge = $("connection-badge");
  badge.textContent = status.sensor_ok ? "En ligne" : "Capteur indisponible";
  badge.className = `badge ${status.sensor_ok ? "ok" : "error"}`;

  const form = $("setpoints-form");
  if (!form.contains(document.activeElement)) {
    $("sp-present").value = status.settings.present_setpoint_c;
    $("sp-away").value = status.settings.absent_setpoint_c;
    $("sp-sleep").value = status.settings.sleep_setpoint_c;
  }

  const controller = status.controller || {};
  const pid = controller.pid || {};
  const controlForm = $("control-form");
  if (!controlForm.contains(document.activeElement)) {
    $("ctrl-mode").value = controller.mode || "hysteresis";
    const periodValue = String(Math.round(Number(pid.period_s || 900)));
    const periodSelect = $("ctrl-period");
    if ([...periodSelect.options].some((option) => option.value === periodValue)) {
      periodSelect.value = periodValue;
    }
    $("ctrl-pwm-mode").value = controller.pwm_mode || "fixed";
    $("pid-sliding-band").value = pid.sliding_band_s ?? 30;
    $("pid-kp").value = pid.kp ?? 0.3;
    $("pid-ki").value = pid.ki ?? 0.01;
    $("pid-kd").value = pid.kd ?? 0;
  }
  const isPid = controller.mode === "pid";
  const controllerBadge = $("controller-badge");
  controllerBadge.textContent = isPid ? "PID duty cycle" : "Hystérésis";
  controllerBadge.classList.toggle("active", isPid);
  const pidSummary = $("pid-summary");
  if (isPid) {
    const pwmMode = controller.pwm_mode || "fixed";
    const periodS = Number(pid.period_s || 900);
    const windowText =
      pwmMode === "sliding"
        ? `fenêtre glissante ${formatDuration(periodS)}, bande ±${Number(pid.sliding_band_s || 30)} s`
        : `fenêtre fixe ${formatDuration(periodS)}`;
    pidSummary.textContent =
      `PID duty cycle · ${windowText} · Kp ${Number(pid.kp || 0)}` +
      ` · Ki ${Number(pid.ki || 0)} /min · Kd ${Number(pid.kd || 0)}`;
  } else {
    pidSummary.textContent = "Hystérésis : chauffage par seuils autour de la consigne.";
  }
  const pidLive = $("pid-live");
  pidLive.classList.toggle("inactive", !isPid);
  const stats = $("pid-stats");
  stats.replaceChildren();
  const dutyBar = $("pid-duty-bar");
  if (isPid) {
    const pwmMode = controller.pwm_mode || "fixed";
    const dutyPct = Math.round(Number(pid.scheduled_duty || 0) * 100);
    const dutyPctClamped = Math.max(0, Math.min(100, dutyPct));
    const onS = Number(pid.scheduled_on_s || 0);
    const elapsedS = Number(pid.elapsed_in_period_s || 0);
    const periodS = Number(pid.period_s || 900);
    dutyBar.style.width = `${dutyPctClamped}%`;
    $("pid-duty-label").textContent =
      pwmMode === "sliding"
        ? `${dutyPctClamped} % sur ${formatDuration(periodS)} (glissante)`
        : `${dutyPctClamped} % · ${formatDuration(onS)} ON / ${formatDuration(periodS)}`;
    const addStat = (label, value) => {
      const item = document.createElement("div");
      item.className = "pid-stat";
      item.textContent = label;
      const strong = document.createElement("strong");
      strong.textContent = value;
      item.appendChild(strong);
      stats.appendChild(item);
    };
    addStat("ON cible", formatDuration(onS));
    addStat(
      pwmMode === "sliding" ? "ON fenêtre" : "Période écoulée",
      `${formatDuration(elapsedS)} / ${formatDuration(periodS)}`,
    );
    addStat("Intégrale", Number(pid.integral || 0).toFixed(2));
    $("pid-info").textContent =
      `Erreur ${formatSigned(pid.error_c, 2)} °C` +
      ` · Kp ${Number(pid.kp || 0)} · Ki ${Number(pid.ki || 0)} · Kd ${Number(pid.kd || 0)}`;
  } else {
    dutyBar.style.width = "0%";
    $("pid-duty-label").textContent = "Hystérésis";
    $("pid-info").textContent = "Régulation par seuils autour de la consigne (±0,5 °C).";
  }

  const presence = status.presence;
  $("presence-info").textContent = presence.enabled
    ? `Téléphone détecté : ${presence.present ? "oui (présent)" : "non (absent)"}`
    : "Détection de présence désactivée";
  $("presence-last").textContent = presence.last_scan_error
    ? `Erreur de scan : ${presence.last_scan_error}`
    : presence.last_seen
      ? `Dernière détection : ${formatDateTime(presence.last_seen)}`
      : "Aucune détection enregistrée";
  document.querySelectorAll("#presence-buttons button").forEach((button) => {
    button.classList.toggle("active", button.dataset.override === presence.override);
  });

  const sleep = status.sleep;
  const slots = (sleep.schedule || []).map((slot) => `${slot.start}–${slot.end}`).join(", ");
  $("sleep-info").textContent = sleep.active
    ? `Mode sommeil actif${slots ? ` (plage ${slots})` : ""}`
    : `Mode sommeil inactif${slots ? ` (plage ${slots})` : ""}`;
  document.querySelectorAll("#sleep-buttons button").forEach((button) => {
    button.classList.toggle("active", button.dataset.override === sleep.override);
  });

  if (document.activeElement !== $("vacation-end")) {
    $("vacation-end").value = toLocalInputValue(status.settings.vacation_end);
  }
  if (document.activeElement !== $("vacation-toggle")) {
    $("vacation-toggle").checked = Boolean(status.settings.vacation_active);
  }

  const alerts = [];
  if (status.safety.sensor_fault) {
    alerts.push("Capteur DHT11 muet : le radiateur est forcé à l'arrêt.");
  }
  if (status.safety.overheat_lock) {
    alerts.push(
      `Température au-dessus du seuil de sécurité (${status.safety.max_temperature_c} °C) : radiateur coupé.`,
    );
  }
  if (presence.last_scan_error) {
    alerts.push(`Détection de présence en erreur : ${presence.last_scan_error}`);
  }
  const zone = $("alert-zone");
  zone.innerHTML = "";
  alerts.forEach((message) => {
    const div = document.createElement("div");
    div.className = "alert danger";
    div.textContent = message;
    zone.appendChild(div);
  });

  const safetyCard = $("safety-card");
  if (status.safety.max_duration_lock) {
    safetyCard.hidden = false;
    $("safety-message").textContent =
      "La durée maximale de chauffe continue a été atteinte. Le radiateur est coupé jusqu'au réarmement manuel.";
  } else {
    safetyCard.hidden = true;
  }
}

async function renderEvents() {
  try {
    const payload = await api("/api/events?limit=25");
    const list = $("events-list");
    list.innerHTML = "";
    const visibleEvents = payload.events.filter(
      (event) => !(event.type === "rf_retry" && event.message.includes("renvoi rapide")),
    );
    if (!visibleEvents.length) {
      const li = document.createElement("li");
      li.className = "empty";
      li.textContent = "Aucun événement pour le moment.";
      list.appendChild(li);
      return;
    }
    visibleEvents.forEach((event) => {
      const li = document.createElement("li");
      const time = document.createElement("time");
      time.textContent = formatDateTime(event.ts);
      const span = document.createElement("span");
      span.textContent = event.message;
      if (
        event.type === "heater_on" ||
        event.type === "overheat" ||
        event.type === "rf_retry"
      ) {
        span.className = "event-on";
      } else if (
        event.type === "heater_off" ||
        event.type === "sensor_restored" ||
        event.type === "safety_reset" ||
        event.type === "rf_confirmed"
      ) {
        span.className = "event-safe";
      }
      li.append(time, span);
      list.appendChild(li);
    });
  } catch (error) {
    console.error(error);
  }
}

async function renderHistory() {
  try {
    const payload = await api(`/api/history?hours=${historyHours}`);
    historyData = payload.measurements || [];
    drawChart();
  } catch (error) {
    console.error(error);
  }
}

function drawChart() {
  const canvas = $("history-chart");
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(320, rect.width);
  const height = 240;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);

  const styles = getComputedStyle(document.documentElement);
  const tempColor = styles.getPropertyValue("--chart-temp").trim();
  const humidityColor = styles.getPropertyValue("--chart-humidity").trim();
  const setpointColor = styles.getPropertyValue("--chart-setpoint").trim();
  const heatColor = styles.getPropertyValue("--chart-heat").trim();
  const gridColor = styles.getPropertyValue("--grid").trim();
  const mutedColor = styles.getPropertyValue("--muted").trim();

  const rows = historyData.filter(
    (row) => row.temperature !== null || row.humidity !== null,
  );
  if (!rows.length) {
    ctx.fillStyle = mutedColor;
    ctx.font = "14px system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Pas encore de mesures enregistrées", width / 2, height / 2);
    return;
  }

  const padding = { left: 42, right: 36, top: 14, bottom: 28 };
  const plotW = width - padding.left - padding.right;
  const plotH = height - padding.top - padding.bottom;
  const values = [];
  rows.forEach((row) => {
    if (row.temperature !== null) values.push(Number(row.temperature));
    if (row.setpoint !== null && row.setpoint !== undefined) values.push(Number(row.setpoint));
  });
  let minVal = Math.min(...values);
  let maxVal = Math.max(...values);
  if (maxVal - minVal < 4) {
    const center = (minVal + maxVal) / 2;
    minVal = center - 2;
    maxVal = center + 2;
  }
  minVal = Math.floor(minVal - 1);
  maxVal = Math.ceil(maxVal + 1);

  const humidityValues = rows
    .filter((row) => row.humidity !== null && row.humidity !== undefined)
    .map((row) => Number(row.humidity));
  let humMin = 0;
  let humMax = 100;
  const hasHumidity = humidityValues.length > 0;
  if (hasHumidity) {
    humMin = Math.min(...humidityValues);
    humMax = Math.max(...humidityValues);
    if (humMax - humMin < 15) {
      const center = (humMin + humMax) / 2;
      humMin = center - 7.5;
      humMax = center + 7.5;
    }
    humMin = Math.max(0, Math.floor(humMin - 5));
    humMax = Math.min(100, Math.ceil(humMax + 5));
    if (humMax - humMin < 10) {
      humMax = Math.min(100, humMin + 10);
    }
  }

  const times = rows.map((row) => new Date(row.ts).getTime());
  const minTime = Math.min(...times);
  const maxTime = Math.max(...times);
  const spanTime = Math.max(1, maxTime - minTime);
  const xFor = (ts) => padding.left + ((ts - minTime) / spanTime) * plotW;
  const yFor = (val) =>
    padding.top + (1 - (val - minVal) / (maxVal - minVal)) * plotH;
  const yForHumidity = (val) =>
    padding.top + (1 - (val - humMin) / (humMax - humMin)) * plotH;

  // Grille et labels Y (température à gauche, humidité à droite)
  ctx.strokeStyle = gridColor;
  ctx.lineWidth = 1;
  ctx.fillStyle = mutedColor;
  ctx.font = "11px system-ui, sans-serif";
  const yTicks = 4;
  for (let i = 0; i <= yTicks; i += 1) {
    const value = minVal + ((maxVal - minVal) * i) / yTicks;
    const y = yFor(value);
    ctx.beginPath();
    ctx.moveTo(padding.left, y);
    ctx.lineTo(width - padding.right, y);
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillStyle = mutedColor;
    ctx.fillText(`${value.toFixed(0)}°`, padding.left - 6, y + 4);
    if (hasHumidity) {
      const humValue = humMin + ((humMax - humMin) * i) / yTicks;
      ctx.textAlign = "left";
      ctx.fillStyle = humidityColor;
      ctx.fillText(`${humValue.toFixed(0)}%`, width - padding.right + 6, y + 4);
    }
  }
  ctx.fillStyle = mutedColor;

  // Bandes de chauffe
  ctx.fillStyle = heatColor;
  let bandStart = null;
  let bandLast = null;
  rows.forEach((row) => {
    const ts = new Date(row.ts).getTime();
    if (row.heater_on) {
      if (bandStart === null) bandStart = ts;
      bandLast = ts;
    } else if (bandStart !== null) {
      ctx.fillRect(
        xFor(bandStart),
        padding.top,
        Math.max(2, xFor(bandLast) - xFor(bandStart)),
        plotH,
      );
      bandStart = null;
      bandLast = null;
    }
  });
  if (bandStart !== null) {
    ctx.fillRect(
      xFor(bandStart),
      padding.top,
      Math.max(2, xFor(bandLast) - xFor(bandStart)),
      plotH,
    );
  }

  // Labels X
  ctx.textAlign = "center";
  const xTicks = 4;
  for (let i = 0; i <= xTicks; i += 1) {
    const ts = minTime + (spanTime * i) / xTicks;
    const label =
      historyHours > 24
        ? new Date(ts).toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit" })
        : formatShortTime(new Date(ts).toISOString());
    ctx.fillStyle = mutedColor;
    ctx.fillText(label, xFor(ts), height - 8);
  }

  // Ligne de consigne (escalier)
  ctx.strokeStyle = setpointColor;
  ctx.lineWidth = 1.5;
  ctx.setLineDash([5, 4]);
  ctx.beginPath();
  let started = false;
  rows.forEach((row) => {
    if (row.setpoint === null || row.setpoint === undefined) return;
    const x = xFor(new Date(row.ts).getTime());
    const y = yFor(Number(row.setpoint));
    if (!started) {
      ctx.moveTo(x, y);
      started = true;
    } else {
      ctx.lineTo(x, y);
    }
  });
  ctx.stroke();
  ctx.setLineDash([]);

  // Ligne d'humidité (axe de droite)
  if (hasHumidity) {
    ctx.strokeStyle = humidityColor;
    ctx.lineWidth = 1.8;
    ctx.lineJoin = "round";
    ctx.beginPath();
    started = false;
    rows.forEach((row) => {
      if (row.humidity === null || row.humidity === undefined) return;
      const x = xFor(new Date(row.ts).getTime());
      const y = yForHumidity(Number(row.humidity));
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();
  }

  // Ligne de température
  ctx.strokeStyle = tempColor;
  ctx.lineWidth = 2.2;
  ctx.lineJoin = "round";
  ctx.beginPath();
  started = false;
  rows.forEach((row) => {
    if (row.temperature === null) return;
    const x = xFor(new Date(row.ts).getTime());
    const y = yFor(Number(row.temperature));
    if (!started) {
      ctx.moveTo(x, y);
      started = true;
    } else {
      ctx.lineTo(x, y);
    }
  });
  ctx.stroke();
}

async function refresh() {
  try {
    const status = await api("/api/status");
    renderStatus(status);
  } catch (error) {
    const badge = $("connection-badge");
    badge.textContent = "Hors ligne";
    badge.className = "badge error";
    console.error(error);
  }
}

function bindEvents() {
  $("setpoints-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const status = await api("/api/setpoints", {
        method: "PATCH",
        body: JSON.stringify({
          present: Number($("sp-present").value),
          away: Number($("sp-away").value),
          sleep: Number($("sp-sleep").value),
        }),
      });
      renderStatus(status);
      toast("Consignes enregistrées");
      renderEvents();
    } catch (error) {
      toast(`Erreur : ${error.message}`);
    }
  });

  $("control-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const status = await api("/api/control", {
        method: "POST",
        body: JSON.stringify({
          controller: $("ctrl-mode").value,
          pwm_mode: $("ctrl-pwm-mode").value,
          period_s: Number($("ctrl-period").value),
          sliding_band_s: Number($("pid-sliding-band").value),
          kp: Number($("pid-kp").value),
          ki: Number($("pid-ki").value),
          kd: Number($("pid-kd").value),
        }),
      });
      renderStatus(status);
      toast("Régulation mise à jour");
      renderEvents();
    } catch (error) {
      toast(`Erreur : ${error.message}`);
    }
  });

  $("presence-buttons").addEventListener("click", async (event) => {
    const button = event.target.closest("button[data-override]");
    if (!button) return;
    try {
      const status = await api("/api/presence/override", {
        method: "POST",
        body: JSON.stringify({ override: button.dataset.override }),
      });
      renderStatus(status);
      toast("Présence mise à jour");
      renderEvents();
    } catch (error) {
      toast(`Erreur : ${error.message}`);
    }
  });

  $("sleep-buttons").addEventListener("click", async (event) => {
    const button = event.target.closest("button[data-override]");
    if (!button) return;
    try {
      const status = await api("/api/sleep/override", {
        method: "POST",
        body: JSON.stringify({ override: button.dataset.override }),
      });
      renderStatus(status);
      toast("Mode sommeil mis à jour");
      renderEvents();
    } catch (error) {
      toast(`Erreur : ${error.message}`);
    }
  });

  $("vacation-save").addEventListener("click", async () => {
    const active = $("vacation-toggle").checked;
    const endValue = $("vacation-end").value;
    const payload = { active, end: active && endValue ? endValue : null };
    try {
      const status = await api("/api/vacation", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderStatus(status);
      toast(active ? "Mode vacances activé" : "Mode vacances désactivé");
      renderEvents();
    } catch (error) {
      toast(`Erreur : ${error.message}`);
    }
  });

  $("history-range").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-hours]");
    if (!button) return;
    historyHours = Number(button.dataset.hours);
    document.querySelectorAll("#history-range button").forEach((el) => {
      el.classList.toggle("active", el === button);
    });
    renderHistory();
  });

  $("safety-reset").addEventListener("click", async () => {
    try {
      const status = await api("/api/safety/reset", { method: "POST" });
      renderStatus(status);
      toast("Sécurité réarmée");
      renderEvents();
    } catch (error) {
      toast(`Erreur : ${error.message}`);
    }
  });

  window.addEventListener("resize", () => drawChart());
}

async function init() {
  bindEvents();
  await refresh();
  await Promise.all([renderHistory(), renderEvents()]);
  setInterval(refresh, 4000);
  setInterval(renderHistory, 15000);
  setInterval(renderEvents, 12000);
}

init();
