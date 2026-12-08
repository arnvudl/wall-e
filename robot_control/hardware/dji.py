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
