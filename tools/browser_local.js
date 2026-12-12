"use strict";

const player = document.querySelector("#player");
const game = document.querySelector("#game");
const canvas = game.getContext("2d", { alpha: false });
const waiting = document.querySelector("#waiting");
const statusTitle = document.querySelector("#status-title");
const statusMessage = document.querySelector("#status-message");
const progress = document.querySelector("#progress");
const retry = document.querySelector("#retry");
const connectionStatus = document.querySelector("#connection-status");
const notice = document.querySelector("#notice");
const toolbar = document.querySelector(".toolbar");
const pin = document.querySelector("#pin");
pin.addEventListener("click", () => {
  const pinned = toolbar.classList.toggle("pinned");
  pin.setAttribute("aria-pressed", String(pinned));
  pin.title = pinned ? "Soltar barra" : "Fijar barra";
  toolbar.classList.remove("touch-open");
});
toolbar.addEventListener("pointerdown", event => {
  if (event.pointerType === "touch") toolbar.classList.add("touch-open");
});
player.addEventListener("pointerdown", event => {
  if (!toolbar.contains(event.target)) toolbar.classList.remove("touch-open");
});
const back = document.querySelector("#back");
const sound = document.querySelector("#sound");
const volume = document.querySelector("#volume");
const level = document.querySelector("#level");
const appearance = document.querySelector("#appearance");
const fullscreen = document.querySelector("#fullscreen");
const stop = document.querySelector("#stop");
const stopDialog = document.querySelector("#stop-dialog");
const videoPacket = "V".charCodeAt(0);
const audioPacket = "A".charCodeAt(0);

function setTheme(studio) {
  document.documentElement.classList.toggle("studio", studio);
  appearance.setAttribute("aria-pressed", String(studio));
  appearance.title = studio ? "Cambiar a Sakura" : "Cambiar a Studio";
}

try {
  setTheme(localStorage.getItem("tlr-theme") !== "sakura");
  const saved = localStorage.getItem("tlr-game-volume");
  if (saved !== null && /^([1-9]?[0-9]|100)$/.test(saved)) volume.value = saved;
} catch { setTheme(true); }
level.value = volume.value + "%";
appearance.addEventListener("click", () => {
  const studio = !document.documentElement.classList.contains("studio");
  setTheme(studio);
  try { localStorage.setItem("tlr-theme", studio ? "studio" : "sakura"); } catch {}
});

let socket;
let statusTimer;
let frameTimer;
let pollGeneration = 0;
let suspended = false;
let manualRetry = false;
let serverStage = "starting";
let receivedFrame = false;
let stopDeadline = 0;
let queuedFrame;
let decodingFrame = false;
let audio;
let gain;
let audioEnabled = false;
let nextAudioTime = 0;
const audioSources = new Set();
const pointers = new Map();
let moveFrame = 0;

function show(stage, title, message = "", loading = false, canRetry = false) {
  player.dataset.stage = stage;
  waiting.hidden = stage === "ready";
  game.hidden = stage !== "ready";
  progress.hidden = !loading;
  retry.hidden = !canRetry;
  if (statusTitle.textContent !== title) statusTitle.textContent = title;
  if (statusMessage.textContent !== message) statusMessage.textContent = message;
  statusMessage.hidden = !message;
  const announcement = message ? `${title}. ${message}` : title;
  if (connectionStatus.textContent !== announcement) connectionStatus.textContent = announcement;
  const connected = socket?.readyState === WebSocket.OPEN;
  back.disabled = !connected || stage !== "ready";
  stop.disabled = !connected || stopDeadline > 0 || serverStage === "stopping";
}

function showNotice(message = "") {
  notice.textContent = message;
  notice.hidden = !message;
}

function send(message) {
  if (socket?.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify(message));
  }
}

function clearAudio() {
  for (const source of audioSources) source.stop();
  audioSources.clear();
  nextAudioTime = 0;
}

function playAudio(packet) {
  if (!audioEnabled || audio?.state !== "running" || (packet.byteLength - 1) % 4) return;
  const samples = (packet.byteLength - 1) / 4;
  if (samples < 1 || samples > 12000) return;

  const now = audio.currentTime;
  if (nextAudioTime > now + 0.22) return;
  if (nextAudioTime < now) nextAudioTime = now + 0.04;
  const buffer = audio.createBuffer(2, samples, 48000);
  const pcm = new DataView(packet, 1);
  const left = buffer.getChannelData(0);
  const right = buffer.getChannelData(1);
  for (let index = 0; index < samples; index++) {
    left[index] = pcm.getInt16(index * 4, true) / 32768;
    right[index] = pcm.getInt16(index * 4 + 2, true) / 32768;
  }
  const source = audio.createBufferSource();
  source.buffer = buffer;
  source.connect(gain);
  audioSources.add(source);
  source.onended = () => {
    audioSources.delete(source);
    source.disconnect();
  };
  source.start(nextAudioTime);
  nextAudioTime += buffer.duration;
}

async function displayFrame(connection, packet) {
  queuedFrame = { connection, packet };
  if (decodingFrame) return;
  decodingFrame = true;
  try {
    while (queuedFrame) {
      const current = queuedFrame;
      queuedFrame = undefined;
      let bitmap;
      try {
        bitmap = await createImageBitmap(new Blob([current.packet.slice(1)], { type: "image/jpeg" }));
        if (socket !== current.connection || serverStage === "stopping" || stopDeadline) continue;
        if (game.width !== bitmap.width || game.height !== bitmap.height) {
          releasePointers();
          game.width = bitmap.width;
          game.height = bitmap.height;
        }
        canvas.drawImage(bitmap, 0, 0);
        if (!receivedFrame) {
          receivedFrame = true;
          clearTimeout(frameTimer);
          if (serverStage !== "error") show("ready", "Juego conectado");
        }
      } catch {
        // A later frame can recover from a failed decode.
      } finally {
        bitmap?.close();
      }
    }
  } finally {
    decodingFrame = false;
  }
}

function connect() {
  if (socket || manualRetry || suspended) return;
  const url = new URL("/play", location.href);
  url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const connection = new WebSocket(url);
  socket = connection;
  connection.binaryType = "arraybuffer";
  connection.addEventListener("open", () => {
    if (socket !== connection) return;
    stop.disabled = !!stopDeadline || serverStage === "stopping";
    if (audioEnabled) send({ type: "audio", enabled: true });
  });
  connection.addEventListener("message", ({ data }) => {
    if (socket !== connection || !(data instanceof ArrayBuffer) || !data.byteLength || stopDeadline) return;
    const type = new DataView(data).getUint8(0);
    if (type === videoPacket) void displayFrame(connection, data);
    if (type === audioPacket) playAudio(data);
  });
  connection.addEventListener("close", event => {
    if (socket !== connection) return;
    disconnect();
    if (suspended || stopDeadline || serverStage === "stopping" || serverStage === "error") return;
    manualRetry = event.code === 1008 || event.code === 1013;
    if (manualRetry) {
      show("error", "Conexión no disponible", "Espera un momento antes de volver a conectar.", false, true);
    } else {
      show("connecting", "Reconectando el juego", "Se ha interrumpido la conexión con el servidor local.", true);
    }
  });
}

function disconnect() {
  const connection = socket;
  socket = undefined;
  receivedFrame = false;
  queuedFrame = undefined;
  clearTimeout(frameTimer);
  frameTimer = undefined;
  releasePointers();
  clearAudio();
  back.disabled = true;
  stop.disabled = true;
  connection?.close();
}

async function pollStatus(generation) {
  try {
    const response = await fetch("/status", { cache: "no-store", signal: AbortSignal.timeout(3500) });
    if (!response.ok) throw new Error("Status unavailable");
    const status = await response.json();
    if (generation !== pollGeneration || suspended) return;
    serverStage = status.stage;
    if (serverStage === "stopping") {
      releasePointers();
      clearAudio();
      show("stopping", "Guardando y cerrando el juego", status.message, true);
      return;
    }
    if (stopDeadline) {
      if (Date.now() < stopDeadline) return;
      stopDeadline = 0;
      showNotice("El servidor aún no ha confirmado el cierre. Puedes volver a pulsar Detener.");
    }
    if (serverStage === "error") {
      releasePointers();
      clearAudio();
      show("error", "El juego no está disponible", status.message);
      return;
    }
    connect();
    if (manualRetry) return;
    if (serverStage === "ready" && receivedFrame) {
      show("ready", "Juego conectado");
    } else if (serverStage === "ready") {
      show("connecting", "Conectando la imagen", "Esperando la primera imagen del juego.", true);
      if (frameTimer === undefined) {
        frameTimer = setTimeout(() => {
          disconnect();
          manualRetry = true;
          show("error", "La imagen no está disponible", "Vuelve a conectar con el juego.", false, true);
        }, 12000);
      }
    } else {
      show("starting", "Preparando el juego", status.message || "La primera vez puede tardar unos minutos.", true);
    }
  } catch {
    if (generation !== pollGeneration || suspended) return;
    if (stopDeadline || serverStage === "stopping") {
      if (!socket) show("stopped", "Juego detenido", "Abre el iniciador para jugar de nuevo.");
      return;
    }
    if (receivedFrame || serverStage === "error") return;
    show("error", "Servidor local no disponible", "Comprueba que el iniciador sigue abierto.", false, true);
  } finally {
    if (generation === pollGeneration && !suspended && player.dataset.stage !== "stopped") {
      statusTimer = setTimeout(() => void pollStatus(generation), receivedFrame ? 3000 : 1100);
    }
  }
}

function refreshStatus() {
  clearTimeout(statusTimer);
  void pollStatus(++pollGeneration);
}

function framePosition(event, outside = false) {
  const rect = game.getBoundingClientRect();
  const scale = Math.min(rect.width / game.width, rect.height / game.height);
  if (!scale) return null;
  const width = game.width * scale;
  const height = game.height * scale;
  const x = (event.clientX - rect.left - (rect.width - width) / 2) / width;
  const y = (event.clientY - rect.top - (rect.height - height) / 2) / height;
  if (!outside && (x < 0 || x > 1 || y < 0 || y > 1)) return null;
  return { x: Math.max(0, Math.min(1, x)), y: Math.max(0, Math.min(1, y)) };
}

function touch(phase, id, point) {
  send({ type: "touch", phase, id, x: point.x, y: point.y });
}

function flushMoves() {
  moveFrame = 0;
  for (const pointer of pointers.values()) {
    if (pointer.moved) {
      pointer.moved = false;
      touch("move", pointer.id, pointer.point);
    }
  }
}

function releasePointer(pointerId, point) {
  const pointer = pointers.get(pointerId);
  if (!pointer) return;
  pointers.delete(pointerId);
  if (pointer.moved) touch("move", pointer.id, pointer.point);
  touch("up", pointer.id, point || pointer.point);
  if (game.hasPointerCapture(pointerId)) game.releasePointerCapture(pointerId);
}

function releasePointers() {
  cancelAnimationFrame(moveFrame);
  moveFrame = 0;
  for (const pointerId of pointers.keys()) releasePointer(pointerId);
}

game.addEventListener("pointerdown", event => {
  if (event.button !== 0 || !receivedFrame || stopDeadline || pointers.has(event.pointerId)) return;
  const point = framePosition(event);
  if (!point) return;
  const used = new Set(Array.from(pointers.values(), pointer => pointer.id));
  let id = 0;
  while (used.has(id)) id++;
  if (id > 9) return;
  game.focus({ preventScroll: true });
  game.setPointerCapture(event.pointerId);
  pointers.set(event.pointerId, { id, point });
  touch("down", id, point);
});

game.addEventListener("pointermove", event => {
  const pointer = pointers.get(event.pointerId);
  if (!pointer) return;
  const point = framePosition(event, true);
  if (!point) return;
  pointer.point = point;
  pointer.moved = true;
  if (!moveFrame) moveFrame = requestAnimationFrame(flushMoves);
});

game.addEventListener("pointerup", event => releasePointer(event.pointerId, framePosition(event, true)));
game.addEventListener("pointercancel", event => releasePointer(event.pointerId));
game.addEventListener("lostpointercapture", event => releasePointer(event.pointerId));
game.addEventListener("contextmenu", event => event.preventDefault());
game.addEventListener("keydown", event => {
  if (!receivedFrame || stopDeadline || event.isComposing || event.ctrlKey || event.altKey || event.metaKey) return;
  if (event.key !== "Enter" && event.key !== "Backspace" && !/^[ -~]$/.test(event.key)) return;
  event.preventDefault();
  send({ type: "key", key: event.key });
});
back.addEventListener("click", () => send({ type: "key", key: "GoBack" }));

window.addEventListener("blur", releasePointers);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) releasePointers();
});

const AudioContextClass = window.AudioContext || window.webkitAudioContext;
sound.parentElement.hidden = !AudioContextClass;
let soundRevision = 0;
async function setAudio(enabled) {
  const revision = ++soundRevision;
  showNotice();
  if (!enabled) {
    audioEnabled = false;
    clearAudio();
  } else {
    try {
      audio ??= new AudioContextClass({ latencyHint: "interactive" });
      if (!gain) {
        gain = audio.createGain();
        gain.gain.value = volume.valueAsNumber / 100;
        gain.connect(audio.destination);
      }
      await audio.resume();
      if (revision !== soundRevision) return;
      audioEnabled = audio.state === "running";
    } catch {
      if (revision !== soundRevision) return;
      audioEnabled = false;
    }
    if (!audioEnabled) showNotice("No se pudo activar el sonido en este navegador.");
  }
  sound.setAttribute("aria-pressed", String(audioEnabled));
  sound.title = audioEnabled ? "Silenciar" : "Activar sonido";
  send({ type: "audio", enabled: audioEnabled });
}
function adjustLevel() {
  level.value = volume.value + "%";
  if (gain) gain.gain.setTargetAtTime(volume.valueAsNumber / 100, audio.currentTime, 0.015);
  try { localStorage.setItem("tlr-game-volume", volume.value); } catch {}
}
volume.addEventListener("input", () => {
  adjustLevel();
  if (!volume.valueAsNumber || !audioEnabled) void setAudio(volume.valueAsNumber > 0);
});
sound.addEventListener("click", () => {
  if (!audioEnabled && !volume.valueAsNumber) {
    volume.value = 50;
    adjustLevel();
  }
  void setAudio(!audioEnabled);
});

fullscreen.hidden = !document.fullscreenEnabled;
fullscreen.addEventListener("click", async () => {
  showNotice();
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await player.requestFullscreen();
  } catch {
    showNotice("No se pudo abrir la pantalla completa.");
  }
});
document.addEventListener("fullscreenchange", () => {
  releasePointers();
  fullscreen.setAttribute("aria-pressed", String(document.fullscreenElement === player));
});

stop.addEventListener("click", () => {
  if (stop.disabled) return;
  releasePointers();
  stopDialog.returnValue = "";
  stopDialog.showModal();
});
stopDialog.addEventListener("close", () => {
  if (stopDialog.returnValue !== "stop" || stop.disabled) return;
  showNotice();
  releasePointers();
  clearAudio();
  send({ type: "stop" });
  stopDeadline = Date.now() + 6000;
  show("stopping", "Guardando y cerrando el juego", "", true);
  refreshStatus();
});

retry.addEventListener("click", () => {
  manualRetry = false;
  disconnect();
  refreshStatus();
});

window.addEventListener("pagehide", () => {
  suspended = true;
  ++pollGeneration;
  clearTimeout(statusTimer);
  releasePointers();
  disconnect();
});
window.addEventListener("pageshow", event => {
  if (!event.persisted) return;
  suspended = false;
  manualRetry = false;
  refreshStatus();
});

refreshStatus();
