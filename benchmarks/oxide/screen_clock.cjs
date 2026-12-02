// Observe timestamp metadata from the same CDP session Puppeteer's recorder uses.
function screenClock(page) {
  const client = page.mainFrame().client;
  let first = null;
  let last = null;
  let count = 0;
  let largestGap = 0;
  function frame(event) {
    const stamp = event.metadata.timestamp;
    if (!Number.isFinite(stamp)) return;
    if (first === null) first = stamp;
    if (last !== null) largestGap = Math.max(largestGap, stamp - last);
    last = stamp;
    count++;
  }
  client.on("Page.screencastFrame",frame);
  return () => {
    client.off("Page.screencastFrame",frame);
    return {first_frame_epoch_s:first,last_frame_epoch_s:last,timestamped_browser_frames:count,
      longest_browser_frame_gap_s:largestGap};
  };
}

module.exports = {screenClock};
