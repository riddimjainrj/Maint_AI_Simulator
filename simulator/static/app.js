const state = { machines: new Map(), sensors: {}, readings: [], seen: new Set(), source: null }
const machineGrid = document.querySelector('#machine-grid')
const streamUrl = `${location.origin}/api/v1/stream`
const readingsUrl = `${location.origin}/api/v1/readings`

const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])
const fmt = (value) => Number(value).toFixed(2)

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.body ? { 'content-type': 'application/json' } : {}), ...options.headers },
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`)
  return body
}

function sensorMarkup(machine, key, sensor) {
  const value = Number(machine.parameters[key])
  const high = sensor.threshold_direction === 'lte' ? value <= sensor.threshold : value >= sensor.threshold
  const fill = Math.min(100, (value / sensor.max) * 100)
  return `<div class="sensor-control ${high ? 'abnormal' : ''}" data-sensor-card="${key}">
    <div class="sensor-kicker"><span>${escapeHtml(key.toUpperCase())}</span><span>MARKER ${sensor.threshold_direction === 'lte' ? '≤' : '≥'} ${sensor.threshold} ${escapeHtml(sensor.unit)}</span></div>
    <label class="sensor-reading-row"><span>${escapeHtml(sensor.label)}</span><span class="sensor-number"><input data-sensor-input="${key}" aria-label="${escapeHtml(machine.asset_name)} ${escapeHtml(sensor.label)}" type="number" min="${sensor.min}" max="${sensor.max}" step="${sensor.step}" value="${fmt(value)}" /><small>${escapeHtml(sensor.unit)}</small></span></label>
    <input class="sensor-range" data-sensor-range="${key}" aria-label="Adjust ${escapeHtml(sensor.label)}" type="range" min="${sensor.min}" max="${sensor.max}" step="${sensor.step}" value="${value}" style="--fill:${fill}%" />
    <div class="sensor-scale"><span>${sensor.min}</span><span>${sensor.max} ${escapeHtml(sensor.unit)}</span></div>
  </div>`
}

function renderMachine(machine) {
  const index = [...state.machines.keys()].indexOf(machine.asset_id)
  const badge = machine.running ? '<span class="run-badge running"><i></i> STREAMING</span>' : '<span class="run-badge"><i></i> STOPPED</span>'
  const parameterOptions = Object.entries(machine.sensors).map(([key, sensor]) => `<option value="${key}" ${machine.ramp_parameter === key ? 'selected' : ''}>Ramp ${escapeHtml(sensor.label)}</option>`).join('')
  const locations = machine.locations.map((location) => `<option value="${escapeHtml(location)}" ${machine.location === location ? 'selected' : ''}>${escapeHtml(location)}</option>`).join('')
  return `<article class="machine-card" data-machine="${escapeHtml(machine.asset_id)}" data-index="${index}">
    <div class="machine-head"><div class="machine-name"><span class="machine-symbol">${index === 0 ? '↻' : '◉'}</span><span><p class="machine-tag">SIMULATED ASSET · ${escapeHtml(machine.tag)}</p><h3>${escapeHtml(machine.asset_name)}</h3><p class="machine-type">${escapeHtml(machine.equipment_type)}</p></span></div>${badge}</div>
    <div class="control-grid">
      <label class="control-field">Measurement point<select data-control="location">${locations}</select></label>
      <label class="control-field">Ramp toward fault<select data-control="ramp"><option value="none" ${!machine.ramp_parameter ? 'selected' : ''}>Normal drift · no fault</option>${parameterOptions}</select></label>
    </div>
    <div class="sensor-grid">${Object.entries(machine.sensors).map(([key, sensor]) => sensorMarkup(machine, key, sensor)).join('')}</div>
    <div class="machine-actions">${machine.running
      ? '<button class="stop-button" type="button" data-action="stop">■ Stop stream</button>'
      : '<button class="start-button" type="button" data-action="start">▶ Start live stream</button>'}
      <button class="snapshot-button" type="button" data-action="snapshot">Send snapshot</button>
      <button class="reset-button" type="button" data-action="reset">Reset values</button>
      <span class="machine-count"><b data-count>${machine.sent_count}</b><small>readings sent</small></span>
    </div>
    <div class="machine-message ${machine.latest?.abnormal ? 'alert' : ''}" role="status"><i></i><span data-message>${escapeHtml(machine.last_message || (machine.latest ? `Latest sample · ${new Date(machine.latest.timestamp).toLocaleTimeString()}` : 'Ready · normal values are loaded.'))}</span></div>
  </article>`
}

function renderMachines() {
  machineGrid.innerHTML = [...state.machines.values()].map(renderMachine).join('') || '<div class="loading-card">No equipment configured.</div>'
  document.querySelector('#asset-count').textContent = String(state.machines.size).padStart(2, '0')
  document.querySelector('#active-streams').textContent = `${[...state.machines.values()].filter((machine) => machine.running).length} / ${state.machines.size}`
}

async function patchMachine(machine, body) {
  try {
    const result = await api(`/api/v1/machines/${encodeURIComponent(machine.asset_id)}`, { method: 'PATCH', body: JSON.stringify(body) })
    Object.assign(machine, result)
    renderMachines()
  } catch (error) {
    toast(error.message, true)
  }
}

function updateMachineFromReading(reading) {
  const machine = state.machines.get(reading.asset_id)
  if (!machine) return
  machine.parameters = { ...reading.parameters }
  machine.latest = reading
  machine.sent_count += 1
  machine.last_message = reading.abnormal
    ? `Threshold marker crossed · ${reading.threshold_hits.map((hit) => { const sensor = machine.sensors[hit.parameter]; return `${hit.parameter} ${fmt(hit.value)} ${sensor?.threshold_direction === 'lte' ? '≤' : '≥'} ${hit.threshold}` }).join(', ')}`
    : `Sample received · ${new Date(reading.timestamp).toLocaleTimeString()} · within configured markers.`
  const card = machineGrid.querySelector(`[data-machine="${CSS.escape(machine.asset_id)}"]`)
  if (!card) return
  card.querySelector('[data-count]').textContent = String(machine.sent_count)
  const message = card.querySelector('[data-message]')
  message.textContent = machine.last_message
  message.closest('.machine-message').classList.toggle('alert', reading.abnormal)
  for (const [key, value] of Object.entries(reading.parameters)) {
    const number = card.querySelector(`[data-sensor-input="${key}"]`)
    const range = card.querySelector(`[data-sensor-range="${key}"]`)
    const config = machine.sensors[key]
    if (!config || !number || !range) continue
    if (document.activeElement !== number) number.value = fmt(value)
    if (document.activeElement !== range) range.value = value
    range.style.setProperty('--fill', `${Math.min(100, value / config.max * 100)}%`)
    card.querySelector(`[data-sensor-card="${key}"]`).classList.toggle('abnormal', config.threshold_direction === 'lte' ? value <= config.threshold : value >= config.threshold)
  }
  document.querySelector('#active-streams').textContent = `${[...state.machines.values()].filter((item) => item.running).length} / ${state.machines.size}`
}

function addReading(reading) {
  const sequence = Number(reading.sequence)
  if (state.seen.has(sequence)) return
  state.seen.add(sequence)
  if (state.seen.size > 4000) state.seen.delete(state.seen.values().next().value)
  state.readings.push(reading)
  if (state.readings.length > 5000) state.readings.splice(0, state.readings.length - 5000)
  updateMachineFromReading(reading)
  document.querySelector('#total-readings').textContent = Number(document.querySelector('#total-readings').textContent || 0) + 1
  drawChart()
}

async function initialize() {
  try {
    const [sensorResponse, machineResponse] = await Promise.all([api('/api/v1/sensors'), api('/api/v1/machines')])
    state.sensors = sensorResponse.sensors
    machineResponse.machines.forEach((machine) => state.machines.set(machine.asset_id, machine))
    renderMachines()
    initializeChart()
    connectStream()
    const readingResponse = await api('/api/v1/readings?limit=1000')
    const historyIds = new Set(readingResponse.readings.map((reading) => Number(reading.sequence)))
    const merged = new Map(state.readings.map((reading) => [Number(reading.sequence), reading]))
    readingResponse.readings.forEach((reading) => merged.set(Number(reading.sequence), reading))
    state.readings = [...merged.values()].sort((a, b) => Number(a.sequence) - Number(b.sequence)).slice(-5000)
    state.readings.forEach((reading) => state.seen.add(Number(reading.sequence)))
    const streamOnly = [...state.seen].filter((sequence) => !historyIds.has(sequence)).length
    document.querySelector('#total-readings').textContent = Number(readingResponse.total_count + streamOnly).toLocaleString()
    for (const machine of state.machines.values()) {
      machine.latest = [...state.readings].reverse().find((reading) => reading.asset_id === machine.asset_id)
    }
    renderMachines()
    drawChart()
  } catch (error) {
    machineGrid.innerHTML = `<div class="loading-card">Could not load simulator API · ${escapeHtml(error.message)}</div>`
    setConnection('error')
  }
}

function connectStream() {
  state.source?.close()
  state.source = new EventSource('/api/v1/stream')
  state.source.onopen = () => setConnection('live')
  state.source.onerror = () => setConnection(state.source.readyState === EventSource.CLOSED ? 'error' : 'reconnecting')
  state.source.addEventListener('telemetry', (event) => {
    try { addReading(JSON.parse(event.data)) }
    catch { toast('A malformed SSE event was skipped.', true) }
  })
}

function setConnection(status) {
  const element = document.querySelector('#connection-state')
  element.className = `connection-state ${status}`
  element.innerHTML = `<i></i>${status === 'live' ? 'SSE connected' : status === 'reconnecting' ? 'Reconnecting' : status === 'error' ? 'API unavailable' : 'Connecting'}`
}

function initializeChart() {
  const assetSelect = document.querySelector('#chart-asset')
  assetSelect.innerHTML = [...state.machines.values()].map((machine) => `<option value="${escapeHtml(machine.asset_id)}">${escapeHtml(machine.asset_name)}</option>`).join('')
  const updateParameters = () => {
    const machine = state.machines.get(assetSelect.value)
    const parameterSelect = document.querySelector('#chart-parameter')
    const previous = parameterSelect.value
    parameterSelect.innerHTML = Object.entries(machine?.sensors ?? {}).map(([key, sensor]) => `<option value="${key}">${escapeHtml(sensor.label)}</option>`).join('')
    if (machine?.sensors[previous]) parameterSelect.value = previous
    drawChart()
  }
  assetSelect.addEventListener('change', updateParameters)
  document.querySelector('#chart-parameter').addEventListener('change', drawChart)
  window.addEventListener('resize', drawChart)
  updateParameters()
}

function linearForecast(values, steps = 6) {
  if (values.length < 8) return []
  const sample = values.slice(-24)
  const meanX = (sample.length - 1) / 2
  const meanY = sample.reduce((sum, value) => sum + value, 0) / sample.length
  const numerator = sample.reduce((sum, value, index) => sum + (index - meanX) * (value - meanY), 0)
  const denominator = sample.reduce((sum, _value, index) => sum + (index - meanX) ** 2, 0)
  const slope = denominator ? numerator / denominator : 0
  return Array.from({ length: steps }, (_, index) => meanY + slope * (sample.length + index - meanX))
}

function outlierIndexes(values) {
  const result = []
  for (let index = 6; index < values.length; index += 1) {
    const baseline = values.slice(Math.max(0, index - 12), index).sort((a, b) => a - b)
    const mid = Math.floor(baseline.length / 2)
    const median = baseline.length % 2 ? baseline[mid] : (baseline[mid - 1] + baseline[mid]) / 2
    const deviations = baseline.map((value) => Math.abs(value - median)).sort((a, b) => a - b)
    const madMid = Math.floor(deviations.length / 2)
    const mad = deviations.length % 2 ? deviations[madMid] : (deviations[madMid - 1] + deviations[madMid]) / 2
    const scale = Math.max(mad * 1.4826, Math.abs(median) * 0.03, 0.1)
    if (Math.abs(values[index] - median) > 3.5 * scale) result.push(index)
  }
  return result
}

function drawChart() {
  const canvas = document.querySelector('#trend-chart')
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  const rect = canvas.getBoundingClientRect()
  const ratio = window.devicePixelRatio || 1
  canvas.width = rect.width * ratio
  canvas.height = rect.height * ratio
  ctx.scale(ratio, ratio)
  const width = rect.width, height = rect.height
  const key = document.querySelector('#chart-parameter').value
  const assetId = document.querySelector('#chart-asset').value
  const machine = state.machines.get(assetId)
  const sensor = machine?.sensors[key]
  if (!sensor) return
  const rows = state.readings.filter((reading) => reading.asset_id === assetId && reading.parameters[key] !== undefined).slice(-70)
  const values = rows.map((reading) => Number(reading.parameters[key]))
  const forecast = linearForecast(values)
  const anomalies = outlierIndexes(values)
  const ceiling = Math.max(sensor.threshold * 1.25, ...values, ...forecast)
  const pad = { left: 32, right: 13, top: 18, bottom: 22 }
  const plotWidth = width - pad.left - pad.right
  const plotHeight = height - pad.top - pad.bottom
  const y = (value) => pad.top + plotHeight - (value / ceiling) * plotHeight
  const totalPoints = values.length + forecast.length
  const x = (index) => pad.left + (totalPoints > 1 ? index * plotWidth / (totalPoints - 1) : plotWidth / 2)

  ctx.clearRect(0, 0, width, height)
  ctx.font = '9px DM Sans, sans-serif'
  ctx.textBaseline = 'middle'
  for (let i = 0; i < 4; i += 1) {
    const value = ceiling * i / 3
    const yy = y(value)
    ctx.strokeStyle = '#e9eee9'; ctx.setLineDash([3, 5]); ctx.beginPath(); ctx.moveTo(pad.left, yy); ctx.lineTo(width - pad.right, yy); ctx.stroke(); ctx.setLineDash([])
    ctx.fillStyle = '#9ca8a0'; ctx.textAlign = 'right'; ctx.fillText(value.toFixed(0), pad.left - 6, yy)
  }
  const markerY = y(sensor.threshold)
  ctx.strokeStyle = '#d7a268'; ctx.setLineDash([5, 4]); ctx.beginPath(); ctx.moveTo(pad.left, markerY); ctx.lineTo(width - pad.right, markerY); ctx.stroke(); ctx.setLineDash([])
  ctx.fillStyle = '#af793f'; ctx.textAlign = 'right'; ctx.fillText(`MARKER ${sensor.threshold_direction === 'lte' ? '≤' : '≥'} ${sensor.threshold} ${sensor.unit}`, width - pad.right, markerY - 8)
  if (values.length) {
    ctx.beginPath(); values.forEach((value, index) => index ? ctx.lineTo(x(index), y(value)) : ctx.moveTo(x(index), y(value)))
    ctx.lineTo(x(values.length - 1), pad.top + plotHeight); ctx.lineTo(x(0), pad.top + plotHeight); ctx.closePath()
    const gradient = ctx.createLinearGradient(0, pad.top, 0, height - pad.bottom); gradient.addColorStop(0, 'rgba(38,139,95,.23)'); gradient.addColorStop(1, 'rgba(38,139,95,0)'); ctx.fillStyle = gradient; ctx.fill()
    ctx.beginPath(); values.forEach((value, index) => index ? ctx.lineTo(x(index), y(value)) : ctx.moveTo(x(index), y(value)))
    ctx.strokeStyle = '#188260'; ctx.lineWidth = 2.2; ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.stroke()
    ctx.beginPath(); ctx.arc(x(values.length - 1), y(values.at(-1)), 3.5, 0, Math.PI * 2); ctx.fillStyle = '#188260'; ctx.fill()
    anomalies.forEach((index) => { ctx.beginPath(); ctx.arc(x(index), y(values[index]), 4, 0, Math.PI * 2); ctx.fillStyle = '#d65f50'; ctx.fill(); ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5; ctx.stroke() })
    if (forecast.length) {
      ctx.beginPath(); ctx.moveTo(x(values.length - 1), y(values.at(-1))); forecast.forEach((value, index) => ctx.lineTo(x(values.length + index), y(value)))
      const crossing = forecast.some((value) => sensor.threshold_direction === 'lte' ? value <= sensor.threshold : value >= sensor.threshold)
      ctx.strokeStyle = crossing ? '#d65f50' : '#4277b7'; ctx.lineWidth = 2.2; ctx.setLineDash([5, 4]); ctx.stroke(); ctx.setLineDash([])
      forecast.forEach((value, index) => { if (sensor.threshold_direction === 'lte' ? value <= sensor.threshold : value >= sensor.threshold) { ctx.beginPath(); ctx.arc(x(values.length + index), y(value), 4, 0, Math.PI * 2); ctx.fillStyle = '#d65f50'; ctx.fill() } })
    }
    document.querySelector('#chart-current').textContent = `${fmt(values.at(-1))} ${sensor.unit}`
    const crossing = forecast.some((value) => sensor.threshold_direction === 'lte' ? value <= sensor.threshold : value >= sensor.threshold)
    document.querySelector('#chart-count').textContent = `${values.length} observed · forecast ${forecast.length ? `+${forecast.length} samples${crossing ? ' · marker crossing' : ''}` : 'needs 8 samples'} · ${anomalies.length} anomalies`
  } else {
    document.querySelector('#chart-current').textContent = `— ${sensor.unit}`
    document.querySelector('#chart-count').textContent = 'Waiting for first sample'
  }
}

machineGrid.addEventListener('input', (event) => {
  const target = event.target
  if (!target.matches('[data-sensor-range]')) return
  const card = target.closest('.machine-card')
  const key = target.dataset.sensorRange
  const value = Number(target.value)
  const number = card.querySelector(`[data-sensor-input="${key}"]`)
  number.value = fmt(value)
  target.style.setProperty('--fill', `${value / Number(target.max) * 100}%`)
  const machine = state.machines.get(card.dataset.machine)
  const sensor = machine.sensors[key]
  card.querySelector(`[data-sensor-card="${key}"]`).classList.toggle('abnormal', sensor.threshold_direction === 'lte' ? value <= sensor.threshold : value >= sensor.threshold)
})

machineGrid.addEventListener('change', async (event) => {
  const target = event.target
  const card = target.closest('.machine-card')
  if (!card) return
  const machine = state.machines.get(card.dataset.machine)
  if (target.matches('[data-control="location"]')) return patchMachine(machine, { location: target.value })
  if (target.matches('[data-control="ramp"]')) return patchMachine(machine, { ramp_parameter: target.value })
  if (target.matches('[data-sensor-input]') || target.matches('[data-sensor-range]')) {
    const parameters = Object.fromEntries([...card.querySelectorAll('[data-sensor-input]')].map((input) => [input.dataset.sensorInput, Number(input.value)]))
    return patchMachine(machine, { parameters })
  }
})

machineGrid.addEventListener('click', async (event) => {
  const button = event.target.closest('button[data-action]')
  if (!button) return
  const card = button.closest('.machine-card')
  const machine = state.machines.get(card.dataset.machine)
  button.disabled = true
  if (button.dataset.action === 'start') await patchMachine(machine, { running: true })
  if (button.dataset.action === 'stop') await patchMachine(machine, { running: false })
  if (button.dataset.action === 'snapshot') {
    try { const reading = await api(`/api/v1/machines/${encodeURIComponent(machine.asset_id)}/snapshot`, { method: 'POST' }); addReading(reading); toast('Snapshot published to the API.') }
    catch (error) { toast(error.message, true) }
    button.disabled = false
  }
  if (button.dataset.action === 'reset') {
    await patchMachine(machine, { ramp_parameter: 'none', parameters: machine.default_parameters })
  }
})

function setEndpoints() {
  document.querySelector('#stream-url').textContent = streamUrl
  document.querySelector('#readings-url').textContent = readingsUrl
  document.querySelector('#consumer-code').textContent = `const source = new EventSource('${streamUrl}?asset_id=P201-COOLING-WATER-PUMP')\nsource.addEventListener('telemetry', (event) => {\n  const reading = JSON.parse(event.data)\n  console.log(reading.asset_id, reading.parameters)\n})`
  document.querySelector('#copy-stream').addEventListener('click', () => copyText(streamUrl))
  document.querySelector('#copy-readings').addEventListener('click', () => copyText(readingsUrl))
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); toast('API URL copied.') }
  catch { toast('Clipboard access is unavailable in this browser.', true) }
}

let toastTimer
function toast(message, error = false) {
  const element = document.querySelector('#toast')
  element.textContent = message
  element.style.color = error ? '#a75041' : ''
  element.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => element.classList.remove('show'), 2300)
}

setEndpoints()
initialize()
