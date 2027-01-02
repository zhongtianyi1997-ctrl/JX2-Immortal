// Read-only desktop directory. Only the operator can publish a game host.
function directory(env) {
  const ip = env.GAME_SERVER_IPV4;
  if (env.PUBLISH_DIRECTORY !== "yes" || typeof ip !== "string") return "";
  const parts = ip.split(".").map(Number);
  if (parts.length !== 4 || parts.join(".") !== ip ||
      parts.some(n => !Number.isInteger(n) || n < 0 || n > 255)) return "";
  const [a,b,c] = parts;
  if ([0,10,127].includes(a) || a >= 224 ||
      (a === 100 && b >= 64 && b <= 127) || (a === 169 && b === 254) ||
      (a === 172 && b >= 16 && b <= 31) ||
      (a === 192 && (b === 168 || (b === 0 && [0,2].includes(c)) || (b === 88 && c === 99))) ||
      (a === 198 && (b === 18 || b === 19 || (b === 51 && c === 100))) ||
      (a === 203 && b === 0 && c === 113)) return "";
  return [
    "[List]", "RegionCount=1", "Region_0=<color=green>JX2 Immortal<color>",
    "AdviceRegion=0", "AdviceSvr=0-0", "[Region_0]", "Count=1",
    "0_Title=JX2 Immortal", "0_Address=" + ip, "0_GroupName=1",
    "[TopServers]", "Count=1", "0_Title=<color=green>JX2 Immortal<color>",
    "0_Server=0,0", ""
  ].join("\r\n");
}

export default {
  fetch(request, env) {
    const path = new URL(request.url).pathname;
    const head = request.method === "HEAD";
    function reply(status, data, extra = {}) {
      return new Response(head ? null : JSON.stringify(data), {
        status, headers: {
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": "no-store",
          "X-Content-Type-Options": "nosniff",
          "X-Robots-Tag": "noindex",
          ...extra
        }
      });
    }
    if (!head && request.method !== "GET") {
      return reply(405, {ok:false, error:"read_only"}, {Allow:"GET, HEAD"});
    }
    const ini = directory(env);
    if (["/", "/health", "/api/client/status"].includes(path)) {
      return reply(200, {
        service:"JX2 Immortal", apiVersion:1, apiOnline:true,
        serverListed:!!ini, gameLoginVerified:false, updateReady:false,
        registrationEnabled:false, jpEnabled:false
      });
    }
    if (path === "/api/client/server-list") {
      return reply(ini ? 200 : 503, {ok:!!ini, ini});
    }
    if (path === "/manifest.json") {
      return reply(503, {ok:false, error:"no_release"});
    }
    return reply(404, {ok:false, error:"not_found"});
  }
};
