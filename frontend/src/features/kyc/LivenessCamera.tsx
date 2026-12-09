import { useEffect, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";

/** Opens the camera, shows an oval guide, captures one JPEG frame (base64) and stops the stream. */
export function LivenessCamera({ onCapture, busy }: { onCapture: (b64: string) => void; busy?: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const [err, setErr] = useState("");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let live = true;
    navigator.mediaDevices?.getUserMedia({ video: { facingMode: "user", width: 640, height: 640 } })
      .then((s) => { if (!live) return s.getTracks().forEach((t) => t.stop()); stream.current = s; if (video.current) { video.current.srcObject = s; setReady(true); } })
      .catch(() => setErr("We couldn't access your camera. Allow camera permission in your browser and try again."));
    return () => { live = false; stream.current?.getTracks().forEach((t) => t.stop()); };
  }, []);

  const shoot = () => {
    const v = video.current;
    if (!v) return;
    const c = document.createElement("canvas");
    c.width = v.videoWidth || 640; c.height = v.videoHeight || 640;
    c.getContext("2d")!.drawImage(v, 0, 0, c.width, c.height);
    onCapture(c.toDataURL("image/jpeg", 0.9));
  };
  return (
    <div className="space-y-3">
      <div className="relative mx-auto aspect-square max-w-sm overflow-hidden rounded-2xl bg-slate-900">
        <video ref={video} autoPlay playsInline muted className="h-full w-full -scale-x-100 object-cover" aria-label="Camera preview" />
        <div className="pointer-events-none absolute left-1/2 top-1/2 h-[75%] w-[60%] -translate-x-1/2 -translate-y-1/2 rounded-[50%] border-4 border-emerald-500" />
      </div>
      <p className="text-center text-xs text-ink-soft">Position your face inside the oval</p>
      {err && <p role="alert" className="text-center text-sm text-red-600">{err}</p>}
      <Button onClick={shoot} disabled={!ready} loading={busy} className="w-full">Take shot</Button>
    </div>
  );
}
