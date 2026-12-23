"""
Pancake Blur — reads short text from pictures with the text recognition that is part of Windows 10 and 11 (Windows.Media.Ocr).
Nothing to download and nothing leaves the PC. When it isn't there, read() answers with empty texts and everything that uses
it carries on without.
"""
import json
import os
import shutil
import subprocess
import tempfile

import engine

SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
[void][Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(20000) | Out-Null; $t.Result }
$ocr = $null
foreach ($l in [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages) { if ($l.LanguageTag -like 'en*') { $ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($l); break } }
if (-not $ocr) { $ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $ocr) { throw 'No text recognition on this PC' }
$out = @{}
foreach ($f in Get-ChildItem -LiteralPath $env:PANCAKE_OCR_DIR -Filter *.png) {
  try {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
    $s = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $d = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $b = Await ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $r = Await ($ocr.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
    $out[$f.BaseName] = $r.Text
    $s.Dispose()
  } catch { $out[$f.BaseName] = '' }
}
$out | ConvertTo-Json -Compress
"""


def folder():
    return tempfile.mkdtemp(prefix="pancake-text-")


def read(d):
    """d: a folder with .png pictures → {name without .png: text}. The folder is removed."""
    try:
        if os.name == "nt":
            p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", "-"], input=SCRIPT.encode("utf-8") + b"\n\n",
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=dict(os.environ, PANCAKE_OCR_DIR=d), creationflags=engine.NO_WINDOW, timeout=180)
            t = p.stdout.decode("utf-8", "replace")
            return {k: str(v or "") for k, v in json.loads(t[t.index("{"):t.rindex("}") + 1]).items()}
        exe = shutil.which("tesseract")                     # the engine on Linux (used for tests)
        out = {}
        for f in sorted(os.listdir(d)) if exe else []:
            p = subprocess.run([exe, os.path.join(d, f), "-", "--psm", "7"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, env=dict(os.environ, OMP_THREAD_LIMIT="1"))
            out[f[:-4]] = p.stdout.decode("utf-8", "replace").strip()
        return out
    except Exception:  # noqa: BLE001
        return {}
    finally:
        shutil.rmtree(d, ignore_errors=True)
