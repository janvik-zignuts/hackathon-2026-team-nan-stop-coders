const TONES = [523, 659, 784];

/** Three short notes. Ends when they were played. */
export async function playTestSound() {
  const context = new AudioContext();
  try {
    await context.resume();
    TONES.forEach((frequency, index) => {
      const at = context.currentTime + index * 0.3;
      const tone = context.createOscillator();
      const volume = context.createGain();
      tone.frequency.value = frequency;
      volume.gain.setValueAtTime(0.2, at);
      volume.gain.exponentialRampToValueAtTime(0.001, at + 0.28);
      tone.connect(volume).connect(context.destination);
      tone.start(at);
      tone.stop(at + 0.3);
    });
    await new Promise((resolve) => setTimeout(resolve, TONES.length * 300 + 200));
  } finally {
    void context.close();
  }
}
