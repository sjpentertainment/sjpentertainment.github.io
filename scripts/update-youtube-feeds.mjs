import fs from "node:fs/promises";

const OUT = "data/youtube-feeds.json";
const CHANNEL_HANDLE = "https://www.youtube.com/@obirambanglanews24";
const SOURCES = [
  { category: "highlights", label: "ICC / official cricket highlights", channelIds: ["UCt2JXOLNxqry7B_4rRZME3Q", "UCpcTrCXblq78GZrTUTLWeBw", "UC0gsMYK1dqQ5KqOQfavVNkg", "UChh-akEbUM8_6ghGVnJd6cQ", "UCbcxFkd6B9xUU54InHv4Tig"] },
  { category: "natok", label: "Bangla drama channels", channelIds: ["UC9FHe3sU-2xmFyEOOHWGbxA", "UCEm3_CDVtH0uMtT5lrM5nTQ", "UCLnxsptAdA9as2YNPIeJ94A"] },
  { category: "movies", label: "Bangla movie channels", channelIds: ["UCBOmfqgTZi7yDp4-3Lr_3lA", "UCGBzBkV-MinlBvHBzZawfLQ"] },
  { category: "music", label: "Official Bangla music labels", channelIds: ["UCID-e04-H5Luw7tKq25QS-w", "UC-OoFRlDgrTF44uqlwA3Bow", "UCA4xQWxn2v9FaYgHDmt4giw"] },
  { category: "entertainment", label: "CMV official entertainment channel", channelIds: ["UCIjLRyywnG8olYXAEVYGYgQ"] },
  { category: "events", label: "T Sports official event and live video channel", channelIds: ["UCCqIQrVd8vknHzLoYzg8OcQ"] }
];

const headers = { "user-agent": "Mozilla/5.0 (compatible; SJPEntertainmentFeedBot/1.0)", accept: "application/atom+xml,application/xml,text/html;q=0.9,*/*;q=0.8" };
const decode = s => String(s || "").replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").trim();
const tag = (xml, name) => decode(xml.match(new RegExp("<" + name + "(?:\\s[^>]*)?>([\\s\\S]*?)</" + name + ">", "i"))?.[1] || "");
async function get(url) {
  const response = await fetch(url, { headers, signal: AbortSignal.timeout(18000) });
  if (!response.ok) throw new Error("HTTP " + response.status + " for " + url);
  return response.text();
}
async function resolveChannelId() {
  const html = await get(CHANNEL_HANDLE);
  const candidates = [
    html.match(/<meta[^>]+itemprop=["']channelId["'][^>]+content=["'](UC[\w-]{22})["']/i)?.[1],
    html.match(/"channelId"\s*:\s*"(UC[\w-]{22})"/)?.[1],
    html.match(/"externalId"\s*:\s*"(UC[\w-]{22})"/)?.[1]
  ].filter(Boolean);
  if (!candidates.length) throw new Error("Could not resolve the Obiram Bangla News 24 channel ID from its official handle page.");
  return candidates[0];
}
function parseFeed(xml, category, source) {
  const entries = [...xml.matchAll(/<entry>([\s\S]*?)<\/entry>/gi)].map(m => m[1]);
  return entries.map(entry => {
    const id = tag(entry, "yt:videoId");
    const title = tag(entry, "title");
    const published_at = tag(entry, "published");
    const thumbnail = entry.match(/<media:thumbnail[^>]+url=["']([^"']+)["']/i)?.[1] || (id ? "https://i.ytimg.com/vi/" + id + "/hqdefault.jpg" : "");
    return id ? { id, title, published_at, thumbnail_url: thumbnail, category, source, video_url: "https://www.youtube.com/watch?v=" + id } : null;
  }).filter(Boolean);
}
async function fetchChannel(channelId, category, source) {
  const xml = await get("https://www.youtube.com/feeds/videos.xml?channel_id=" + encodeURIComponent(channelId));
  return parseFeed(xml, category, source);
}
const previous = await fs.readFile(OUT, "utf8").then(JSON.parse).catch(() => ({ categories: {}, own_channel: { items: [] } }));
const categories = {};
let total = 0;
for (const source of SOURCES) {
  const results = await Promise.allSettled(source.channelIds.map(id => fetchChannel(id, source.category, source.label)));
  const items = results.flatMap(r => r.status === "fulfilled" ? r.value : []);
  const unique = [...new Map(items.map(item => [item.id, item])).values()]
    .sort((a,b) => Date.parse(b.published_at || 0) - Date.parse(a.published_at || 0)).slice(0, 30);
  if (!unique.length && previous.categories?.[source.category]?.items?.length) {
    categories[source.category] = previous.categories[source.category];
    console.log("Keeping last good " + source.category + " snapshot; no source answered.");
  } else {
    categories[source.category] = { updated_at: new Date().toISOString(), sources: source.channelIds, items: unique };
  }
  total += categories[source.category].items.length;
  console.log(source.category + ": " + categories[source.category].items.length + " videos");
}
let ownChannel = previous.own_channel || { items: [] };
try {
  const channelId = await resolveChannelId();
  const items = await fetchChannel(channelId, "obiram", "Obiram Bangla News 24");
  if (items.length) ownChannel = { channel_id: channelId, channel_url: CHANNEL_HANDLE, updated_at: new Date().toISOString(), items: [...new Map(items.map(x => [x.id,x])).values()].slice(0, 20) };
  console.log("Obiram Bangla News 24: " + ownChannel.items.length + " videos");
} catch (error) {
  console.warn("Own-channel feed unavailable; keeping the last good channel snapshot:", error.message);
}
if (!total && !ownChannel.items?.length) throw new Error("All YouTube feeds failed or returned empty; refusing to overwrite the previous feed snapshot.");
await fs.mkdir("data", { recursive: true });
await fs.writeFile(OUT, JSON.stringify({ updated_at: new Date().toISOString(), source: "Public YouTube RSS feeds", categories, own_channel: ownChannel }, null, 2) + "\n");
console.log("Wrote " + OUT);
