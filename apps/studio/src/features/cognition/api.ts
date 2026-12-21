import { useQuery } from "@tanstack/react-query";
export async function api<T = unknown>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const file = body instanceof Blob;
  const r = await fetch("/api/v1/" + path, {
    method,
    cache: "no-store",
    headers: {
      Authorization: "Bearer " + sessionStorage.getItem("xerxes.cognition"),
      ...(body
        ? { "Content-Type": file ? body.type : "application/json" }
        : {}),
    },
    body: file ? body : JSON.stringify(body),
  });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : (d.detail?.[0]?.msg ?? "Runtime unavailable"),
    );
  }
  if (r.headers.get("content-type")?.startsWith("image/"))
    return (await r.blob()) as T;
  return r.json();
}
export function useData<T>(path: string, interval = 0) {
  return useQuery({
    queryKey: ["cognition", path],
    queryFn: () => api<T>(path),
    enabled: !!path,
    retry: false,
    refetchInterval: interval || false,
    gcTime: 0,
  });
}
