// Mock of the YouTube IFrame Player API, enough for testing Nghe YouTube.
(function () {
  const calls = window.__calls = [];
  const LISTS = window.__MOCK_LISTS || {PLtest123456: ['AAAAAAAAAAA', 'BBBBBBBBBBB', 'CCCCCCCCCCC']};
  const DUR = window.__MOCK_DUR || {};
  function Player(el, opts) {
    const me = this;
    this.o = opts; this.ev = opts.events || {};
    this.state = -1; this.vid = null; this.pl = null; this.idx = 0; this.t = 0; this.since = 0; this.rate = 1; this.broken = {};
    const f = document.createElement('div');
    f.id = 'mockplayer'; f.style.cssText = 'position:absolute;inset:0;background:#222;color:#888;display:grid;place-items:center;font:12px sans-serif';
    f.textContent = 'YouTube (giả lập)';
    document.getElementById(el).replaceWith(f);
    window.__player = this;
    setTimeout(() => me.fire('onReady', null), 50);
    setInterval(() => me.tick(), 100);
  }
  const P = Player.prototype;
  P.fire = function (n, d) { if (this.ev[n]) this.ev[n]({target: this, data: d}); };
  P.setState = function (s) { if (s === 1) this.since = Date.now(); else if (this.state === 1) this.t = this.getCurrentTime(); this.state = s; this.fire('onStateChange', s); };
  P.dur = function () { return DUR[this.vid] || 600; };
  P.getCurrentTime = function () { return this.state === 1 ? Math.min(this.dur(), this.t + (Date.now() - this.since) / 1000 * this.rate) : this.t; };
  P.getDuration = function () { return this.vid ? this.dur() : 0; };
  P.getVideoData = function () { return {video_id: this.vid, title: this.vid ? 'Tiêu đề ' + this.vid.slice(0, 3) : ''}; };
  P.getPlaylist = function () { return this.pl ? this.pl.slice() : null; };
  P.getPlaylistIndex = function () { return this.pl ? this.idx : -1; };
  P.getPlayerState = function () { return this.state; };
  P.getPlaybackRate = function () { return this.rate; };
  P.setPlaybackRate = function (r) { calls.push(['setPlaybackRate', r]); if (this.state === 1) { this.t = this.getCurrentTime(); this.since = Date.now(); } this.rate = r; this.fire('onPlaybackRateChange', r); };
  P._load = function (vid, start, cue) {
    const me = this;
    if (this.state === 1) this.t = this.getCurrentTime();
    this.vid = vid; this.t = start || 0;
    setTimeout(() => {
      if (me.broken[vid]) { me.setState(-1); me.fire('onError', me.broken[vid]); return; }
      if (cue) me.setState(5); else { me.setState(-1); me.setState(3); me.setState(1); }
    }, 30);
  };
  P.loadVideoById = function (o) { calls.push(['loadVideoById', o.videoId, o.startSeconds || 0]); this.pl = null; this._load(o.videoId, o.startSeconds, false); };
  P.cueVideoById = function (o) { calls.push(['cueVideoById', o.videoId, o.startSeconds || 0]); this.pl = null; this._load(o.videoId, o.startSeconds, true); };
  P._pl = function (a, index, start, cue, name) {
    let ids, i = index || 0, st = start || 0;
    if (Array.isArray(a)) { ids = a; calls.push([name, 'ids', a.length, a[0], i, st]); }
    else { ids = LISTS[a.list]; i = a.index || 0; st = a.startSeconds || 0; calls.push([name, a.list, i, st]); }
    if (!ids) { const me = this; setTimeout(() => me.fire('onError', 100), 30); return; }
    this.pl = ids.slice(); this.idx = i;
    this._load(this.pl[i], st, cue);
  };
  P.loadPlaylist = function (a, i, s) { this._pl(a, i, s, false, 'loadPlaylist'); };
  P.cuePlaylist = function (a, i, s) { this._pl(a, i, s, true, 'cuePlaylist'); };
  P.playVideoAt = function (i) { calls.push(['playVideoAt', i]); if (!this.pl) return; this.idx = i; this._load(this.pl[i], 0, false); };
  P.nextVideo = function () { if (this.pl && this.idx + 1 < this.pl.length) this.playVideoAt(this.idx + 1); };
  P.previousVideo = function () { if (this.pl && this.idx > 0) this.playVideoAt(this.idx - 1); };
  P.playVideo = function () { calls.push(['playVideo']); if (this.vid && this.state !== 1) this.setState(1); };
  P.pauseVideo = function () { calls.push(['pauseVideo']); if (this.state === 1 || this.state === 3) this.setState(2); };
  P.seekTo = function (t) { calls.push(['seekTo', Math.round(t)]); this.t = t; this.since = Date.now(); if (this.state === 5 || this.state === 0) this.setState(1); };
  P.tick = function () {
    if (this.state === 1 && this.getCurrentTime() >= this.dur()) {
      this.t = this.dur(); this.setState(0);
      if (this.pl && this.idx + 1 < this.pl.length) { this.idx++; this._load(this.pl[this.idx], 0, false); }
    }
  };
  // test helpers
  P.__setTime = function (t) { this.t = t; this.since = Date.now(); };
  P.__systemPause = function () { if (this.state === 1) this.setState(2); };
  window.YT = {Player, PlayerState: {ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5}};
  setTimeout(() => window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady(), 0);
})();
