"use client";

interface Props {
  liveUrl: string | null;
  inProgress: boolean;
  progressText: string | null;
  lastScreenshot: string | null;
}

export function BrowserFrame({ liveUrl, inProgress, progressText, lastScreenshot }: Props) {
  if (!liveUrl) {
    return (
      <div className="panel h-full">
        <div className="panel-header">Browser</div>
        <div className="panel-body h-[calc(100%-3rem)] flex items-center justify-center text-muted-500 text-sm">
          No browser session yet
        </div>
      </div>
    );
  }

  return (
    <div className="panel h-full overflow-hidden flex flex-col">
      <div className="panel-header flex items-center justify-between">
        <span>Browser · live</span>
        {inProgress && (
          <span className="flex items-center gap-1.5 text-amber-300 normal-case tracking-normal">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
            {progressText || "Working…"}
          </span>
        )}
      </div>
      <div className="flex-1 relative bg-bg-900">
        <iframe
          src={liveUrl}
          title="Live browser"
          allow="autoplay; clipboard-read; clipboard-write"
          className="w-full h-full"
          sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox"
        />
        {inProgress && lastScreenshot && (
          <div className="absolute bottom-3 right-3 w-48 aspect-video rounded-md overflow-hidden border-2 border-amber-400/50 shadow-lg">
            <img
              src={lastScreenshot}
              alt="Latest step"
              className="w-full h-full object-cover"
            />
          </div>
        )}
      </div>
    </div>
  );
}