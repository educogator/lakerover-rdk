import proto


def test_roundtrip():
    line = proto.build('CMD', 35, -10)
    assert line.startswith('$CMD,35,-10*') and line.endswith('\n')
    assert proto.parse(line) == ('CMD', ['35', '-10'])


def test_bad_checksum_and_format():
    good = proto.build('HB', 7)
    assert proto.parse(good) == ('HB', ['7'])
    bad = good.replace('*', '*0')[:-2] + '\n'
    assert proto.parse(bad) is None
    assert proto.parse('HB,7*00') is None
    assert proto.parse('$HB,7') is None
    assert proto.parse('') is None


def test_parser_stream_handles_split_and_garbage():
    p = proto.LineParser()
    a = proto.build('HB', 1)
    b = proto.build('HB', 2)
    out = p.feed(a[:5].encode())
    assert out == []
    out = p.feed((a[5:] + 'garbage\n' + b).encode())
    assert [m[1][0] for m in out] == ['1', '2']
    assert p.bad == 1 and p.good == 2


def test_parser_overflow_does_not_crash():
    p = proto.LineParser()
    p.feed(b'x' * 1000)
    assert p.overflow == 1
    assert p.feed(proto.build('HB', 3).encode()) == [('HB', ['3'])]


def test_telemetry_roundtrip_with_missing_values():
    line = proto.telemetry(5, 'AUTO', 'X5', 12.94, None, 28.44, None, 35.2, 41.0, 57.0, None,
                           0.0, 'G', 'UP', False, 35.4, 35.4, 18, None)
    typ, f = proto.parse(line)
    assert typ == 'TLM'
    d = proto.parse_telemetry(f)
    assert d['vbat'] == 12.94 and d['ibat'] is None and d['tbat'] is None
    assert d['thr_l'] == 35 and d['hb_age'] == -1 and d['estop'] == 0
    assert d['state'] == 'AUTO' and d['reel'] == 'UP'
