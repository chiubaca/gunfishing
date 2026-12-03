"""Decode all four WebMs; check size, frame count and millisecond timestamp grid."""
import json
from pathlib import Path
import sys

import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst

Gst.init(None)
bundle = Path(sys.argv[1]).resolve()
control = Path(__file__).resolve().parents[2]/'boot-flex-01/candidate/live-flex/candidate.webm'


def audit(file, fps, count):
    pipeline = Gst.parse_launch('filesrc name=src ! matroskademux ! vp8dec ! appsink name=sink sync=false')
    pipeline.get_by_name('src').set_property('location', str(file))
    sink = pipeline.get_by_name('sink')
    pipeline.set_state(Gst.State.PLAYING)
    times = []
    try:
        while sample := sink.emit('try-pull-sample', 10*Gst.SECOND):
            cap = sample.get_caps().get_structure(0)
            assert (cap.get_value('width'), cap.get_value('height')) == (1440, 900)
            times.append(sample.get_buffer().pts / Gst.SECOND)
        msg = pipeline.get_bus().timed_pop_filtered(Gst.SECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS)
        assert msg and msg.type == Gst.MessageType.EOS, msg.parse_error() if msg else 'No EOS'
        assert len(times) == count, (file, len(times), count)
        max_error = max(abs(t-i/fps) for i,t in enumerate(times))
        assert max_error < .0011, (file,max_error)
        return {'size':[1440,900], 'frames':len(times), 'fps':fps, 'last':times[-1], 'ptsErrorSeconds':max_error}
    finally:
        pipeline.set_state(Gst.State.NULL)


result = {
    'B': audit(control, 30, 606),
    '02': audit(bundle/'candidate/candidate.webm', 30, 606),
    'Sprint': audit(bundle/'native/sprint.webm', 48, 96),
    'Run': audit(bundle/'native/run.webm', 48, 128),
}
(bundle/'media-check.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result))
