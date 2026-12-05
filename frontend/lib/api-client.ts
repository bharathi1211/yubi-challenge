import type {
  BondCreatePayload,
  BondListResponse,
  BondRecord,
  CashFlowScheduleResponse,
  DashboardSummaryResponse,
  ElasticityAnalyzeRequest,
  ElasticityAnalyzeResponse,
  ElasticityScenarioListResponse,
  HealthResponse,
  MarketDataCreatePayload,
  MarketDataListResponse,
  MarketDataSnapshot,
  MarketDataSource,
  PricingCalculateRequest,
  PricingCalculationResult,
  PricingHistoryListResponse,
} from "@/types/api";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!configured) {
    return DEFAULT_API_BASE_URL;
  }
  return configured.replace(/\/+$/, "");
}

export class ApiClientError extends Error {
  public readonly status: number | null;
  public readonly code: string | null;
  public readonly url: string;

  constructor(
    message: string,
    url: string,
    status: number | null = null,
    code: string | null = null
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.url = url;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path.startsWith("/") ? path : `/${path}`}`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 8000);

  if (init?.signal) {
    if (init.signal.aborted) {
      controller.abort();
    } else {
      init.signal.addEventListener("abort", () => controller.abort(), {
        once: true,
      });
    }
  }

  try {
    const response = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
      cache: "no-store",
    });

    if (!response.ok) {
      let detail = `HTTP ${response.status} ${response.statusText}`;
      let code: string | null = null;
      try {
        const body = (await response.json()) as {
          detail?: string | Array<{ msg?: string; loc?: unknown[] }>;
          code?: string;
        };
        if (typeof body?.detail === "string") {
          detail = body.detail;
        } else if (Array.isArray(body?.detail) && body.detail.length > 0) {
          detail = body.detail
            .map((d) => d.msg ?? JSON.stringify(d))
            .join("; ");
        }
        if (body?.code) {
          code = body.code;
        }
      } catch {
        // Ignore JSON parse errors on non-JSON error responses
      }
      throw new ApiClientError(detail, url, response.status, code);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError(
        `Request timed out connecting to ${url}`,
        url,
        null
      );
    }
    const message =
      error instanceof Error ? error.message : "Network request failed";
    throw new ApiClientError(
      `Unable to reach backend at ${baseUrl}: ${message}`,
      url,
      null
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

export function fetchBackendHealth(
  signal?: AbortSignal
): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health", { signal });
}

export function fetchDashboardSummary(): Promise<DashboardSummaryResponse> {
  return requestJson<DashboardSummaryResponse>("/api/v1/dashboard/summary");
}

export function listBonds(search?: string): Promise<BondListResponse> {
  const q = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return requestJson<BondListResponse>(`/api/v1/bonds${q}`);
}

export function createBond(payload: BondCreatePayload): Promise<BondRecord> {
  return requestJson<BondRecord>("/api/v1/bonds", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateBond(
  bondId: string,
  payload: Partial<BondCreatePayload>
): Promise<BondRecord> {
  return requestJson<BondRecord>(`/api/v1/bonds/${bondId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteBond(bondId: string): Promise<void> {
  return requestJson<void>(`/api/v1/bonds/${bondId}`, {
    method: "DELETE",
  });
}

export function calculatePricing(
  payload: PricingCalculateRequest
): Promise<PricingCalculationResult> {
  return requestJson<PricingCalculationResult>("/api/v1/pricing/calculate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listPricingHistory(
  limit = 25
): Promise<PricingHistoryListResponse> {
  return requestJson<PricingHistoryListResponse>(
    `/api/v1/pricing/history?limit=${limit}`
  );
}

export function getCashFlowsForResult(
  resultId: string
): Promise<CashFlowScheduleResponse> {
  return requestJson<CashFlowScheduleResponse>(
    `/api/v1/pricing/results/${resultId}/cash-flows`
  );
}

export function listMarketData(
  dataSource?: MarketDataSource
): Promise<MarketDataListResponse> {
  const q = dataSource ? `?data_source=${encodeURIComponent(dataSource)}` : "";
  return requestJson<MarketDataListResponse>(`/api/v1/market-data${q}`);
}

export function createMarketData(
  payload: MarketDataCreatePayload
): Promise<MarketDataSnapshot> {
  return requestJson<MarketDataSnapshot>("/api/v1/market-data", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function analyzeElasticity(
  payload: ElasticityAnalyzeRequest
): Promise<ElasticityAnalyzeResponse> {
  return requestJson<ElasticityAnalyzeResponse>("/api/v1/elasticity/analyze", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listElasticityScenarios(
  limit = 25
): Promise<ElasticityScenarioListResponse> {
  return requestJson<ElasticityScenarioListResponse>(
    `/api/v1/elasticity/scenarios?limit=${limit}`
  );
}
