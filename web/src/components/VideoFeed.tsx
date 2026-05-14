interface Props {
  frameUrl: string | null;
}

/**
 * Displays the live or analysed video feed from the backend.
 *
 * Renders a ``<img>`` element whose ``src`` is a Blob URL updated
 * each time a new JPEG frame arrives over the WebSocket.
 */
export function VideoFeed({ frameUrl }: Props) {
  return (
    <div className="h-full flex items-center justify-center bg-black rounded-lg overflow-hidden">
      {frameUrl ? (
        <img
          src={frameUrl}
          alt="Live feed"
          className="max-w-full max-h-full object-contain"
        />
      ) : (
        <p className="text-gray-600 text-sm">No video feed</p>
      )}
    </div>
  );
}
