<CsoundSynthesizer>
<CsOptions>
-o %OUT% -W -d
</CsOptions>
<CsInstruments>
sr = 48000
ksmps = 32
nchnls = 1
0dbfs = 1

; p4 = peak freq (Hz), p5 = end freq (Hz, pitch drop), p6 = amp, p7 = body decay,
; p8 = noise amp, p9 = noise decay, p10 = noise center freq, p11 = noise bandwidth
instr 1
  idur = p3
  ipeakf = p4
  iendf = p5
  iamp = p6
  ibodydecay = p7
  inoiseamp = p8
  inoisedecay = p9
  inoisecf = p10
  inoisebw = p11

  ; pitch envelope: quick downward sweep, like a kick drum "punch"
  kfreq expon ipeakf, idur, iendf

  ; body: sine with exponential amplitude decay + fast attack
  kbodyenv expon iamp, idur, 0.0001
  aattack linseg 0, 0.003, 1, idur-0.003, 1
  abody oscili kbodyenv*aattack, kfreq

  ; sub layer, an octave down, for weight
  asub oscili kbodyenv*0.4*aattack, kfreq*0.5

  ; filtered noise burst for the "thud" texture (real heart sounds aren't pure tone)
  anoiseenv expon inoiseamp, inoisedecay, 0.0001
  anoise rnd31 1, 1
  anoisef butterbp anoise, inoisecf, inoisebw
  anoiseout = anoisef * anoiseenv

  asum = abody + asub + anoiseout
  ; gentle soft saturation for warmth
  asat = tanh(asum*1.6) * 0.85

  out asat
endin
</CsInstruments>
<CsScore>
; lub: instr 1, start 0, dur, peakf, endf, amp, bodydecay, noiseamp, noisedecay, noisecf, noisebw
i 1 0 0.22 62 38 0.95 0.09 0.5 0.05 180 120
</CsScore>
</CsoundSynthesizer>
