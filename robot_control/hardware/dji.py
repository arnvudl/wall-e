"""Bounded recovery from invalid video packets, shared by DJI preview and measurement."""


def decoded_frames(capture,on_invalid=None,max_invalid=30):
    from av.error import InvalidDataError

    invalid=0
    for packet in capture.demux(video=0):
        try:
            frames=packet.decode()
        except InvalidDataError as error:
            invalid+=1
            if on_invalid is not None:on_invalid(invalid)
            if invalid>=max_invalid:
                raise RuntimeError(f'DJI : {invalid} paquets vidéo illisibles sans image valide. '
                                   'Vérifier câble/port USB et mode Webcam, puis relancer.') from error
            continue
        for frame in frames:
            invalid=0
            yield frame


def capture_worker(folder):
    """Minimal disposable reader: avoid importing metrology into the acquisition process."""
    from pathlib import Path
    import av
    import cv2

    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    saved=0
    with av.open('video=OsmoAction6',format='dshow',options={'video_size':'1920x1080','framerate':'30'}) as camera:
        for i,frame in enumerate(decoded_frames(camera)):
            if i<15:continue
            image=frame.to_ndarray(format='bgr24')
            if not cv2.imwrite(str(folder/f'{saved:02}.png'),image):
                raise OSError('Image DJI non enregistrée.')
            saved+=1
            if saved==7:break


if __name__=='__main__':
    import sys
    if len(sys.argv)==3 and sys.argv[1]=='capture':capture_worker(sys.argv[2])
    else:raise SystemExit('Lecteur interne DJI : capture DOSSIER')
