/* Qcar Voice & Cloud LLM Demo - English chat + board-microphone voice over Socket.IO */
const socket = io(`http://${window.location.host}`);
const $ = (id) => document.getElementById(id);

const input = $('input');
const sendBtn = $('sendBtn');
const clearBtn = $('clearBtn');
const messages = $('messages');
const composer = $('composer');
const voiceStartBtn = $('voiceStartBtn');
const micTestBtn = $('micTestBtn');
const speakTestBtn = $('speakTestBtn');
const stopBtn = $('stopBtn');
const robotStateDot = $('robotStateDot');
const robotStateText = $('robotStateText');
const micTestStatus = $('micTestStatus');
const voiceHint = $('voiceHint');

let connected = false;
let ready = false;
let voiceReady = false;
let voiceActive = false;
let micTestActive = false;
let busy = false;
let seq = 0;
let watchdog = null;
let toastTimer = null;

const ROBOT_LABELS = {
  idle: 'Idle',
  listening: 'Listening',
  thinking: 'Thinking',
  speaking: 'Speaking',
  error: 'Error',
};

/* ------------------------------------------------------------------ utils */
function setConn(text, state) {
  $('connText').textContent = text;
  $('connDot').className = 'dot ' + state;
}

function toast(text) {
  const el = $('toast');
  el.textContent = text;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
}

function showNotice(text) {
  $('noticeText').textContent = text;
  $('notice').classList.remove('hidden');
}

function hideNotice() {
  $('notice').classList.add('hidden');
}

function scrollToBottom() {
  messages.scrollTop = messages.scrollHeight;
}

function addMessage(role, text) {
  const row = document.createElement('div');
  row.className = 'msg ' + role;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;
  row.appendChild(bubble);
  messages.appendChild(row);
  scrollToBottom();
}

function addWelcome() {
  addMessage(
    'system',
    "Hi! I'm Qcar. Use Test mic to check English recognition without moving the robot, " +
      "or press Start voice and say “turn left”, “turn right” or “stop”.",
  );
}

/* ------------------------------------------------------------------ state */
function updateControls() {
  const canSend = connected && ready && !busy && !voiceActive && !micTestActive;
  input.disabled = !canSend;
  sendBtn.disabled = !canSend;
  clearBtn.disabled = !connected || busy || voiceActive || micTestActive;
  voiceStartBtn.disabled = !connected || !voiceReady || voiceActive || micTestActive;
  micTestBtn.disabled = !connected || !voiceReady || voiceActive || micTestActive;
  speakTestBtn.disabled = !connected || voiceActive || micTestActive;
  stopBtn.disabled = !connected;
  composer.classList.toggle('busy', busy || voiceActive || micTestActive);
  input.placeholder = voiceActive
    ? 'Voice mode is active — press STOP to end it.'
    : micTestActive
      ? 'Microphone test is active — press STOP to end it.'
      : 'Type a message in English…';
}

function applyState(state) {
  ready = !!(state && state.ready);
  voiceReady = !!(state && state.voice_ready);
  if (voiceHint) voiceHint.textContent = (state && state.voice_hint) || '';
  const chip = $('modelChip');
  if (ready) {
    chip.textContent = `${state.provider || 'cloud'} · ${state.model || ''}`;
    hideNotice();
  } else {
    chip.textContent = 'CloudLLM · not configured';
    const fallback = 'CloudLLM is not configured. Put your API key at the top of ' +
      'python/main.py (or in App Lab’s CloudLLM Brick Configuration), then restart the app.';
    showNotice((state && state.error) || fallback);
  }
  if (state && state.max_chars) input.maxLength = Number(state.max_chars) || 600;
  updateControls();
}

function applyRobotState(payload) {
  if (!payload) return;
  voiceActive = !!payload.active;
  const state = ROBOT_LABELS[payload.state] ? payload.state : 'idle';
  robotStateDot.className = 'state-dot ' + state;
  robotStateText.textContent = ROBOT_LABELS[state];
  robotStateText.title = payload.message || '';
  if (voiceHint) voiceHint.textContent = payload.message || '';
  updateControls();
}

/* ------------------------------------------------------------------ events */
socket.on('connect', () => {
  connected = true;
  ready = false;
  voiceReady = false;
  setConn('Connected', 'on');
  updateControls();
  socket.emit('get_chat_state', {});
  socket.emit('get_voice_state', {});
  socket.emit('get_mic_test_state', {});
});

socket.on('disconnect', () => {
  connected = false;
  ready = false;
  voiceReady = false;
  voiceActive = false;
  micTestActive = false;
  if (micTestStatus) micTestStatus.textContent = '';
  setConn('Disconnected', 'off');
  showNotice('Connection lost. Reconnecting…');
  updateControls();
});

socket.on('chat_state', (state) => {
  if (state) applyState(state);
});

socket.on('chat_reply', (data) => {
  if (!data || data.seq !== seq) return;
  if (watchdog) {
    clearTimeout(watchdog);
    watchdog = null;
  }
  busy = false;
  if (data.ok && data.text) {
    addMessage('assistant', data.text);
  } else {
    addMessage('error', data.error || 'The request failed.');
  }
  updateControls();
  input.focus();
});

socket.on('chat_cleared', (data) => {
  if (data && data.ok === false) {
    addMessage('error', data.error || 'Could not clear the conversation.');
    return;
  }
  messages.innerHTML = '';
  seq += 1;                 // ignore any late reply from the old conversation
  addWelcome();
  input.focus();
});

socket.on('voice_state', (payload) => {
  applyRobotState(payload);
});

socket.on('mic_test_state', (payload) => {
  if (!payload) return;
  micTestActive = !!payload.active;
  if (micTestStatus) {
    micTestStatus.textContent = micTestActive
      ? (payload.message || 'Listening for English…')
      : '';
  }
  updateControls();
});

socket.on('mic_test_result', (data) => {
  if (!data) return;
  if (data.ok && data.text) {
    const latency = data.elapsed_s ? ` (${data.elapsed_s}s)` : '';
    addMessage('mic', `🎤 Mic test heard: “${data.text}”${latency}`);
  } else {
    addMessage('error', (data && data.error) || 'Microphone test failed.');
  }
  updateControls();
});

socket.on('speak_test_result', (data) => {
  if (!data) return;
  if (data.ok) {
    addMessage('system', '🔊 Cloud TTS sample played on the robot speaker.');
  } else {
    addMessage('error', data.error || 'Text-to-speech playback failed.');
  }
  updateControls();
});

socket.on('voice_transcript', (data) => {
  const text = (data && data.text) || '';
  if (text) addMessage('user', text);
});

socket.on('voice_reply', (data) => {
  if (!data) return;
  if (data.ok && data.text) {
    addMessage('assistant', data.text);
  } else {
    addMessage('error', data.text || 'The voice request failed.');
  }
  updateControls();
});

/* ------------------------------------------------------------------ send */
function send() {
  if (!connected || !ready || busy || voiceActive) return;
  const text = input.value.trim();
  if (!text) return;

  addMessage('user', text);
  input.value = '';
  const mySeq = ++seq;
  busy = true;
  updateControls();
  socket.emit('chat', { rc: true, seq: mySeq, text });

  if (watchdog) clearTimeout(watchdog);
  watchdog = setTimeout(() => {
    if (!busy || mySeq !== seq) return;
    watchdog = null;
    busy = false;
    updateControls();
    addMessage('error', 'No reply yet. The request may still be running; check the App Lab logs.');
  }, 60000);
}

composer.addEventListener('submit', (e) => {
  e.preventDefault();
  send();
});

input.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    send();
  }
});

clearBtn.addEventListener('click', () => {
  if (!connected || busy || voiceActive) return;
  socket.emit('chat_clear', { rc: true });
});

voiceStartBtn.addEventListener('click', () => {
  if (!connected || !voiceReady || voiceActive || micTestActive) return;
  socket.emit('voice_start', { rc: true });
  toast('Opening the robot microphone…');
});

micTestBtn.addEventListener('click', () => {
  if (!connected || !voiceReady || voiceActive || micTestActive) return;
  socket.emit('mic_test_start', { rc: true });
  toast('Listening for your English — no robot motion');
});

speakTestBtn.addEventListener('click', () => {
  if (!connected || voiceActive || micTestActive) return;
  socket.emit('speak_test', { rc: true });
  toast('Playing a cloud TTS sample on the robot speaker…');
});

stopBtn.addEventListener('click', () => {
  if (!connected) return;
  socket.emit('robot_stop', { rc: true });
});

/* ------------------------------------------------------------------ boot */
addWelcome();
updateControls();
