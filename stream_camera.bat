@echo off

rem Streams a USB camera from Windows to the dev container as MJPEG over HTTP.
rem Use this in place of passing the camera through with usbipd, which corrupts webcam frames.
rem In the container, open http://host.docker.internal:<port>/cam.mjpg
rem
rem Usage: stream_camera.bat ["camera name"] [size] [fps] [port]
rem   Defaults: "icspring camera" 640x480 30 8090
rem   List camera names with: ffmpeg -hide_banner -list_devices true -f dshow -i dummy
rem Needs ffmpeg: winget install ffmpeg
setlocal

set "CAMERA=%~1"
if "%CAMERA%"=="" set "CAMERA=icspring camera"
set "SIZE=%~2"
if "%SIZE%"=="" set "SIZE=640x480"
set "FPS=%~3"
if "%FPS%"=="" set "FPS=30"
set "PORT=%~4"
if "%PORT%"=="" set "PORT=8090"

where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo ffmpeg not found. Install it with: winget install ffmpeg 1>&2
    exit /b 1
)

echo Streaming "%CAMERA%" at %SIZE% %FPS% fps on http://host.docker.internal:%PORT%/cam.mjpg
echo Press Ctrl+C to stop.

rem ffmpeg serves one client and then exits, so restart it for the next connection.
rem -c:v copy passes the camera's own MJPEG frames through without re-encoding them.
:loop
ffmpeg -hide_banner -loglevel warning -f dshow -vcodec mjpeg -video_size %SIZE% -framerate %FPS% ^
    -i video="%CAMERA%" -c:v copy -f mpjpeg -listen 1 http://0.0.0.0:%PORT%/cam.mjpg
rem Wait a second before retrying so a missing camera doesn't make it spin.
rem ping works here even when input is redirected, unlike timeout.
ping -n 2 127.0.0.1 >nul
goto loop
