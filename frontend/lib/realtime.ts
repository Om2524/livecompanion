/**
 * Direct WebRTC connection to OpenAI Realtime, browser-side.
 *
 * The Trainer Stage webpage (running inside Recall.ai's bot Chromium)
 * opens a peer connection to OpenAI Realtime via the unified SDP interface.
 */

const API_BASE =
  typeof window !== "undefined" && window.location.port === "3000"
    ? "/api"
    : "http://127.0.0.1:8000";

export interface RealtimeHandlers {
  onConnectionStateChange?: (state: RTCPeerConnectionState) => void;
  onAgentTranscript?: (text: string, isFinal: boolean) => void;
  onUserTranscript?: (text: string, isFinal: boolean) => void;
  onToolCall?: (name: string, args: any, callId: string) => Promise<any>;
  onError?: (err: Error) => void;
}

export interface RealtimeConnection {
  pc: RTCPeerConnection;
  dataChannel: RTCDataChannel;
  audioElement: HTMLAudioElement;
  inputStream: MediaStream;
  close: () => void;
}

export async function connectRealtime(
  sessionId: string,
  voice: string = "alloy",
  handlers: RealtimeHandlers = {},
): Promise<RealtimeConnection> {
  // 1. Create the peer connection
  const pc = new RTCPeerConnection();

  // 2. Audio element for agent voice output (played via hidden <audio>)
  const audioElement = document.createElement("audio");
  audioElement.autoplay = true;
  pc.ontrack = (e) => {
    audioElement.srcObject = e.streams[0];
    handlers.onConnectionStateChange?.(pc.connectionState);
  };

  // 3. Capture meeting audio via getUserMedia.
  //    Recall.ai auto-grants mic permission when the page is loaded via
  //    output_media, so this works without user interaction.
  let inputStream: MediaStream;
  try {
    inputStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
  } catch (err: any) {
    throw new Error(
      `Failed to capture meeting audio: ${err.message}. ` +
        `If running outside Recall.ai, mic permission may need to be granted.`
    );
  }
  inputStream.getTracks().forEach((track) => pc.addTrack(track, inputStream));

  // 4. Data channel for tool calls + session events
  const dataChannel = pc.createDataChannel("oai-events", { ordered: true });
  dataChannel.onopen = () => {
    handlers.onConnectionStateChange?.("connected" as any);
  };
  dataChannel.onclose = () => {
    handlers.onConnectionStateChange?.("disconnected" as any);
  };
  dataChannel.onerror = (e) => {
    handlers.onError?.(new Error(`Data channel error: ${JSON.stringify(e)}`));
  };
  dataChannel.onmessage = async (e) => {
    try {
      const event = JSON.parse(e.data);
      await handleRealtimeEvent(event, handlers);
    } catch (err: any) {
      handlers.onError?.(err);
    }
  };

  // 5. Create SDP offer
  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);

  // 6. Exchange SDP via our backend (which proxies to OpenAI)
  const r = await fetch(`${API_BASE}/realtime/sdp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sdp: offer.sdp,
      session_id: sessionId,
      voice,
    }),
  });
  if (!r.ok) {
    const text = await r.text();
    throw new Error(`Realtime SDP exchange failed: ${r.status} ${text}`);
  }
  const answer = await r.json();

  // 7. Set remote description
  await pc.setRemoteDescription({
    type: answer.type as RTCSdpType,
    sdp: answer.sdp,
  });

  pc.oniceconnectionstatechange = () => {
    handlers.onConnectionStateChange?.(pc.connectionState);
  };

  return {
    pc,
    dataChannel,
    audioElement,
    inputStream,
    close: () => {
      try {
        dataChannel.close();
        inputStream.getTracks().forEach((t) => t.stop());
        pc.close();
      } catch {
        // ignore
      }
    },
  };
}

async function handleRealtimeEvent(
  event: any,
  handlers: RealtimeHandlers,
): Promise<void> {
  switch (event.type) {
    case "response.audio_transcript.delta":
    case "response.output_audio_transcript.delta":
      handlers.onAgentTranscript?.(event.delta || "", false);
      break;
    case "response.audio_transcript.done":
    case "response.output_audio_transcript.done":
      handlers.onAgentTranscript?.(event.transcript || "", true);
      break;
    case "conversation.item.input_audio_transcript.delta":
    case "input_audio_transcription.delta":
      handlers.onUserTranscript?.(event.delta || "", false);
      break;
    case "conversation.item.input_audio_transcript.done":
    case "input_audio_transcription.done":
      handlers.onUserTranscript?.(event.transcript || "", true);
      break;
    case "response.function_call_arguments.done":
      // Realtime wants to call a tool. Route to backend, send result back.
      await routeToolCall(event, handlers);
      break;
    case "error":
      handlers.onError?.(new Error(event.error?.message || "Realtime error"));
      break;
  }
}

async function routeToolCall(
  event: any,
  handlers: RealtimeHandlers,
): Promise<void> {
  const name = event.name;
  const callId = event.call_id;
  let args: any = {};
  try {
    args = event.arguments ? JSON.parse(event.arguments) : {};
  } catch {
    // arguments may be a JSON string
  }
  const sessionId = args.session_id || args.sessionId || "";

  let result: any;
  try {
    result = await handlers.onToolCall?.(name, args, callId);
    if (result === undefined) {
      // Default routing if no handler provided
      result = await defaultRouteToolCall(name, args, sessionId);
    }
  } catch (err: any) {
    result = { error: err.message };
  }

  // Send the result back to Realtime via the data channel
  const dataChannel = (handlers as any).__dataChannel;
  if (dataChannel && dataChannel.readyState === "open") {
    dataChannel.send(
      JSON.stringify({
        type: "conversation.item.create",
        item: {
          type: "function_call_output",
          call_id: callId,
          output: JSON.stringify(result),
        },
      }),
    );
    // Trigger a response so the model uses the tool output
    dataChannel.send(JSON.stringify({ type: "response.create" }));
  }
}

async function defaultRouteToolCall(
  name: string,
  args: any,
  sessionId: string,
): Promise<any> {
  if (name === "list_skills") {
    const r = await fetch(`${API_BASE}/planner/skills`);
    return r.json();
  }
  if (name === "next_action" && sessionId) {
    const r = await fetch(`${API_BASE}/sessions/${sessionId}/next-action`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args),
    });
    return r.json();
  }
  if (name === "evaluate_result" && sessionId) {
    const r = await fetch(`${API_BASE}/sessions/${sessionId}/evaluate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args),
    });
    return r.json();
  }
  if (name === "extract_intent") {
    const r = await fetch(`${API_BASE}/planner/extract-intent`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args),
    });
    return r.json();
  }
  if (name === "replan" && sessionId) {
    const r = await fetch(`${API_BASE}/planner/replan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args),
    });
    return r.json();
  }
  return { error: `Unknown tool: ${name}` };
}

export function sendUserText(dataChannel: RTCDataChannel, text: string): void {
  if (dataChannel.readyState !== "open") return;
  dataChannel.send(
    JSON.stringify({
      type: "conversation.item.create",
      item: {
        type: "message",
        role: "user",
        content: [{ type: "input_text", text }],
      },
    }),
  );
  dataChannel.send(JSON.stringify({ type: "response.create" }));
}