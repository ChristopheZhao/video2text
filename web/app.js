(() => {
  const $ = (id) => document.getElementById(id);
  const file = $("file");
  const provider = $("provider");
  const format = $("format");
  const rate = $("rate");
  const diar = $("diar");
  const btn = $("btn");
  const hint = $("hint");
  const progress = $("progress");
  const result = $("result");
  const metaEl = $("meta");
  const segEl = $("segments");
  const copyBtn = $("copyText");

  function updateButtonState() {
    const ok = file.files && file.files.length > 0;
    btn.disabled = !ok;
    hint.textContent = ok ? "" : "请先选择音频文件";
  }

  file.addEventListener("change", updateButtonState);

  async function transcribe() {
    const form = new FormData();
    form.append("file", file.files[0]);
    form.append("provider", provider.value);
    form.append("diarization", diar.checked ? "true" : "false");
    
    // Check if it's video or audio
    const isVideo = document.querySelector('input[name="fileType"]:checked').value === "video";
    const endpoint = isVideo ? "/video2text" : "/transcribe";
    
    if (isVideo) {
      // Video-specific parameters
      form.append("audio_format", format.value || "mp3");
      form.append("bitrate", "96k");
      if (rate.value) form.append("sample_rate", rate.value);
      form.append("mono", "true");
    } else {
      // Audio-specific parameters
      if (format.value) form.append("format_hint", format.value);
      if (rate.value) form.append("sample_rate", rate.value);
    }

    progress.style.display = "block";
    progress.textContent = isVideo ? "正在提取音频并转写..." : "正在上传并提交任务...";
    result.style.display = "none";
    metaEl.textContent = "";
    segEl.textContent = "";

    try {
      const resp = await fetch((window.API_BASE || "") + endpoint, {
        method: "POST",
        body: form,
      });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const data = await resp.json();
      progress.textContent = "转写完成";
      result.style.display = "block";

      metaEl.textContent = JSON.stringify(data.meta, null, 2);
      segEl.textContent = data.segments.map(s => `${s.index}. [${s.start.toFixed(2)}-${s.end.toFixed(2)}] ${s.text}`).join("\n");
    } catch (e) {
      progress.textContent = "出错：" + e.message;
    }
  }

  btn.addEventListener("click", transcribe);

  copyBtn.addEventListener("click", () => {
    const text = segEl.textContent || "";
    navigator.clipboard.writeText(text);
  });

  updateButtonState();
})();


