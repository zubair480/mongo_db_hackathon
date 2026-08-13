# Record these NOW, in a quiet room

Open-mic capture on a loud stage will fail. So the demo plays pre-recorded
engineer answers instead. Record each line below to the given filename (WAV or
MP3), in this folder. Read them naturally, like a floor engineer talking.

| file       | say roughly |
|------------|-------------|
| `eng_01.wav` | "First thing, I pull the reflow profile and look at the preheat ramp on the small parts." |
| `eng_02.wav` | "If the ramp is over about two and a half degrees a second on the 0402s, one pad wets before the other and stands the part up. If the ramp is clean, it is not thermal — then I go check placement." |
| `eng_03.wav` | "Then I look for a draft — uneven airflow across that zone. Usually a panel gap letting air in." |

Then, ONCE while you still have wifi:

```bash
DEMO_MODE=true python run_demo.py --precache   # caches all interviewer TTS
```

After that you can turn wifi OFF and `DEMO_MODE=true python run_demo.py` runs
the whole thing — capture, websocket tick, cloned-voice answer, consent mute —
with zero network.

> This is also the voice you clone for "Ray." Use a consenting teammate or a
> stock voice. Never clone a real, named, non-consenting person.
