// audio-processor.js - AudioWorklet for efficient audio processing
class AudioProcessor extends AudioWorkletProcessor {
    constructor() {
        super();
        this.bufferSize = 8192; // Increased buffer size for smoother audio
        this.audioBuffer = new Int16Array(this.bufferSize);
        this.bufferIndex = 0;
        this.lastSample = 0; // For smoothing

        // Listen for messages from main thread
        this.port.onmessage = (event) => {
            if (event.data.type === 'send_audio') {
                // Send accumulated audio data
                if (this.bufferIndex > 0) {
                    const audioChunk = this.audioBuffer.slice(0, this.bufferIndex);
                    this.port.postMessage({
                        type: 'audio_chunk',
                        data: audioChunk.buffer
                    }, [audioChunk.buffer]);
                    this.bufferIndex = 0;
                }
            }
        };
    }

    process(inputs, outputs, parameters) {
        const input = inputs[0];
        if (!input || !input[0]) return true;

        const inputData = input[0]; // Float32Array from microphone

        // Convert Float32 to Int16 with smoothing to reduce distortion
        for (let i = 0; i < inputData.length; i++) {
            // Apply soft clipping and smoothing to reduce sibilance
            let sample = inputData[i];
            
            // Soft clipping to prevent harsh distortion (less aggressive)
            sample = Math.tanh(sample * 0.9); // Reduced gain for better dynamic range
            
            // Less aggressive low-pass filter to preserve high frequencies for Spanish "S"
            sample = this.lastSample * 0.05 + sample * 0.95;
            this.lastSample = sample;
            
            // Convert to Int16 with proper scaling
            sample = Math.max(-0.99, Math.min(0.99, sample)); // Prevent clipping
            this.audioBuffer[this.bufferIndex] = Math.round(sample * 32767);
            this.bufferIndex++;
            
            if (this.bufferIndex >= this.bufferSize) {
                // Buffer full, send chunk
                const audioChunk = this.audioBuffer.slice();
                this.port.postMessage({
                    type: 'audio_chunk',
                    data: audioChunk.buffer
                }, [audioChunk.buffer]);
                this.bufferIndex = 0;
            }
        }

        return true;
    }
}

registerProcessor('audio-processor', AudioProcessor);