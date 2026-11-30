import { proxyApiRequest, type PagesProxyEnv } from "../_shared/proxy";

export const onRequest = ({ request, env }: {
  request: Request;
  env: PagesProxyEnv;
}): Promise<Response> => proxyApiRequest(request, env);
