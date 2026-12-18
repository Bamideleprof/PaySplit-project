import { useEffect, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const ALLOWED_TYPES = ["image/jpeg", "image/png"];

/** Supports camera capture and normal JPEG/PNG photo uploads. */
export function LivenessCamera({
  onCapture,
  busy,
}: {
  onCapture: (b64: string) => void;
  busy?: boolean;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const [err, setErr] = useState("");
  const [cameraError, setCameraError] = useState("");
  const [ready, setReady] = useState(false);
  const [preview, setPreview] = useState("");

  const stopCamera = () => {
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    setReady(false);
  };

  useEffect(() => {
    let live = true;

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Camera access is unavailable. You can upload a photo instead.");
      return () => {
        live = false;
      };
    }

    navigator.mediaDevices
      .getUserMedia({
        video: { facingMode: "user", width: 640, height: 640 },
      })
      .then((s) => {
        if (!live) {
          s.getTracks().forEach((track) => track.stop());
          return;
        }

        stream.current = s;

        if (video.current) {
          video.current.srcObject = s;
          setReady(true);
        }
      })
      .catch(() => {
        if (live) {
          setCameraError(
            "Camera unavailable or permission denied. You can upload a photo instead."
          );
        }
      });

    return () => {
      live = false;
      stream.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  const shoot = () => {
    const v = video.current;

    if (!v || !ready || !v.videoWidth || !v.videoHeight) {
      setErr("Camera is not ready. Please try again or upload a photo.");
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = v.videoWidth;
    canvas.height = v.videoHeight;

    const context = canvas.getContext("2d");

    if (!context) {
      setErr("Could not capture the image. Please upload a photo instead.");
      return;
    }

    context.drawImage(v, 0, 0, canvas.width, canvas.height);

    const image = canvas.toDataURL("image/jpeg", 0.9);

    setErr("");
    setPreview(image);
    stopCamera();
    onCapture(image);
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];

    if (!file) return;

    setErr("");

    if (!ALLOWED_TYPES.includes(file.type)) {
      setErr("Please select a JPEG or PNG image.");
      event.target.value = "";
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setErr("Image is too large. Please select an image smaller than 5 MB.");
      event.target.value = "";
      return;
    }

    if (file.size === 0) {
      setErr("The selected image is empty. Please choose another photo.");
      event.target.value = "";
      return;
    }

    const reader = new FileReader();

    reader.onload = () => {
      if (typeof reader.result !== "string") {
        setErr("Could not read the selected image. Please try again.");
        return;
      }

      setPreview(reader.result);
      onCapture(reader.result);
    };

    reader.onerror = () => {
      setErr("Could not read the selected image. Please try another photo.");
    };

    reader.readAsDataURL(file);
  };

  return (
    <div className="space-y-4">
      <div className="relative mx-auto aspect-square max-w-sm overflow-hidden rounded-2xl bg-slate-900">
        {preview ? (
          <img
            src={preview}
            alt="Selected selfie preview"
            className="h-full w-full object-cover"
          />
        ) : (
          <>
            <video
              ref={video}
              autoPlay
              playsInline
              muted
              className="h-full w-full -scale-x-100 object-cover"
              aria-label="Camera preview"
            />
            {ready && (
              <div className="pointer-events-none absolute left-1/2 top-1/2 h-[75%] w-[60%] -translate-x-1/2 -translate-y-1/2 rounded-[50%] border-4 border-emerald-500" />
            )}
          </>
        )}
      </div>

      <p className="text-center text-xs text-ink-soft">
        {preview
          ? "Photo selected. Make sure your face is clearly visible."
          : "Position your face inside the oval when using your camera."}
      </p>

      {cameraError && (
        <p className="rounded-xl bg-amber-50 p-3 text-center text-sm text-amber-800">
          {cameraError}
        </p>
      )}

      {err && (
        <p role="alert" className="text-center text-sm text-red-600">
          {err}
        </p>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        <Button
          onClick={shoot}
          disabled={!ready || busy}
          loading={busy && ready}
          className="w-full"
        >
          <span className="inline-flex items-center justify-center gap-2">
            <span aria-hidden="true">📷</span>
            Take selfie
          </span>
        </Button>

        <Button
          type="button"
          variant="outline"
          disabled={busy}
          className="w-full"
          onClick={() => fileInput.current?.click()}
        >
          <span className="inline-flex items-center justify-center gap-2">
            <span aria-hidden="true">🖼️</span>
            Upload photo
          </span>
        </Button>
      </div>

      <input
        ref={fileInput}
        type="file"
        accept="image/jpeg,image/png"
        onChange={handleFileChange}
        disabled={busy}
        className="hidden"
        aria-label="Choose a JPEG or PNG selfie"
      />

      <p className="text-center text-xs text-ink-soft">
        Upload a JPEG or PNG image, maximum 5 MB.
      </p>
    </div>
  );
}
