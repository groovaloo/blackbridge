<CsoundSynthesizer>
<CsOptions>
-o dub.wav -W -d
</CsOptions>
<CsInstruments>
sr = 48000
ksmps = 32
nchnls = 1
0dbfs = 1

instr 1
  idur = p3
  ipeakf = p4
  iendf = p5
  iamp = p6
  ibodydecay = p7
  inoiseamp = p8
  inoisedecay = p9
  inoisecutoff = p10

  ; near-constant pitch, only a tiny drop -- a fast Hz sweep on a pure sine
  ; is a classic "laser zap", which reads as metallic on a short percussive hit
  kfreq expon ipeakf, idur, iendf
  kbodyenv expon iamp, idur, 0.0001
  aattack linseg 0, 0.003, 1, idur-0.003, 1
  abody oscili kbodyenv*aattack, kfreq
  asub oscili kbodyenv*0.4*aattack, kfreq*0.5

  ; lowpass-filtered noise burst, not bandpass -- bandpass narrows into a
  ; resonant ring (documented Csound behaviour, that's the actual cause of
  ; the metallic sound); lowpass just softens noise into a natural thud
  anoiseenv expon inoiseamp, inoisedecay, 0.0001
  anoise rnd31 1, 1
  anoisef tone anoise, inoisecutoff
  anoiseout = anoisef * anoiseenv

  asum = abody + asub + anoiseout
  asat = tanh(asum*1.05) * 0.85
  out asat
endin
</CsInstruments>
<CsScore>
; dub: shorter, higher, quieter than lub. pitch barely moves (48->44, not
; 48->32) and noise is lowpassed at 300Hz, not bandpassed -- both changes
; aimed straight at removing the metallic ring.
i 1 0 0.16 48 44 0.55 0.07 0.15 0.04 300
</CsScore>
</CsoundSynthesizer>
