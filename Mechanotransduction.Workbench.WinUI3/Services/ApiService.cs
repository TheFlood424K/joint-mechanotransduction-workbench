using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading.Tasks;

namespace Mechanotransduction_Workbench_WinUI3.Services;

public class ApiException : Exception
{
    public string? ErrorMessage { get; }
    public int StatusCode { get; }

    public ApiException(string message, int statusCode = 0, string? errorMessage = null)
        : base(message)
    {
        StatusCode = statusCode;
        ErrorMessage = errorMessage;
    }
}

public class ApiService
{
    private readonly HttpClient _httpClient;
    private readonly string _baseUrl;
    private readonly JsonSerializerOptions _jsonOptions;

    public ApiService(string baseUrl = "http://127.0.0.1:8000")
    {
        _baseUrl = baseUrl.TrimEnd('/');
        _httpClient = new HttpClient
        {
            Timeout = TimeSpan.FromSeconds(30)
        };
        _jsonOptions = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true,
            PropertyNamingPolicy = null,
            TypeInfoResolver = WorkbenchJsonContext.Default
        };
    }

    public string BaseUrl => _baseUrl;

    public async Task<T> GetAsync<T>(string path)
    {
        var url = $"{_baseUrl}{path}";
        var response = await _httpClient.GetAsync(url);
        if (!response.IsSuccessStatusCode)
        {
            var errorBody = await response.Content.ReadAsStringAsync();
            throw new ApiException(
                $"GET {path} failed with status {(int)response.StatusCode}",
                (int)response.StatusCode,
                errorBody);
        }
        var json = await response.Content.ReadAsStringAsync();
        return JsonSerializer.Deserialize<T>(json, _jsonOptions)
            ?? throw new ApiException($"GET {path} returned null/empty result");
    }

    public async Task<TResponse> PostAsync<TRequest, TResponse>(string path, TRequest? request = null) where TRequest : class?
    {
        var url = $"{_baseUrl}{path}";
        var content = request != null
            ? new StringContent(
                JsonSerializer.Serialize(request, _jsonOptions),
                System.Text.Encoding.UTF8,
                new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"))
            : null;
        var response = await _httpClient.PostAsync(url, content);
        if (!response.IsSuccessStatusCode)
        {
            var errorBody = await response.Content.ReadAsStringAsync();
            throw new ApiException(
                $"POST {path} failed with status {(int)response.StatusCode}",
                (int)response.StatusCode,
                errorBody);
        }
        var json = await response.Content.ReadAsStringAsync();
        return JsonSerializer.Deserialize<TResponse>(json, _jsonOptions)
            ?? throw new ApiException($"POST {path} returned null/empty result");
    }

    public async Task<bool> HealthCheckAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_baseUrl}/api/papers/stats/summary");
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }
}

// Data models matching FastAPI responses
public record PaperStatsSummary(
    [property: JsonPropertyName("total_papers")] int TotalPapers,
    [property: JsonPropertyName("total_causal_chains")] int TotalCausalChains,
    [property: JsonPropertyName("by_channel")] Dictionary<string, int> ByChannel,
    [property: JsonPropertyName("by_disease_context")] Dictionary<string, int> ByDiseaseContext,
    [property: JsonPropertyName("by_cell_type")] Dictionary<string, int> ByCellType,
    [property: JsonPropertyName("by_study_type")] Dictionary<string, int> ByStudyType);

public record PathwayTrace(
    [property: JsonPropertyName("stimulus")] StimulusInfo Stimulus,
    [property: JsonPropertyName("transducers")] List<TransducerInfo> Transducers,
    [property: JsonPropertyName("signals")] List<Dictionary<string, object>> Signals,
    [property: JsonPropertyName("transcription_factors")] List<Dictionary<string, object>> TranscriptionFactors,
    [property: JsonPropertyName("cytokine_outputs")] List<Dictionary<string, object>> CytokineOutputs,
    [property: JsonPropertyName("cell_type")] string CellType,
    [property: JsonPropertyName("disease_context")] string DiseaseContext);

public record StimulusInfo(
    [property: JsonPropertyName("type")] string Type,
    [property: JsonPropertyName("magnitude")] double? Magnitude,
    [property: JsonPropertyName("unit")] string? Unit);

public record TransducerInfo(
    [property: JsonPropertyName("channel")] string? Channel,
    [property: JsonPropertyName("expression_level")] string? ExpressionLevel);

public record PipelineResponse(
    [property: JsonPropertyName("success")] bool Success,
    [property: JsonPropertyName("stats")] PipelineStats Stats,
    [property: JsonPropertyName("errors")] List<string> Errors);

public record PipelineStats(
    [property: JsonPropertyName("papers_found")] int PapersFound,
    [property: JsonPropertyName("papers_processed")] int PapersProcessed,
    [property: JsonPropertyName("papers_failed")] int PapersFailed,
    [property: JsonPropertyName("chains_extracted")] int ChainsExtracted,
    [property: JsonPropertyName("chains_stored")] int ChainsStored,
    [property: JsonPropertyName("duration_seconds")] double DurationSeconds);

public record CollectionResponse(
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("papers_collected")] int PapersCollected,
    [property: JsonPropertyName("chains_extracted")] int ChainsExtracted,
    [property: JsonPropertyName("errors")] List<string> Errors,
    [property: JsonPropertyName("warnings")] List<string> Warnings);

public record PaperSearchResponse(
    [property: JsonPropertyName("papers")] List<Dictionary<string, object>> Papers,
    [property: JsonPropertyName("total")] int Total,
    [property: JsonPropertyName("query")] string Query);

public record ComparisonTableResponse(
    [property: JsonPropertyName("table_markdown")] string TableMarkdown,
    [property: JsonPropertyName("paper_count")] int PaperCount);

public record ContradictionItem(
    [property: JsonPropertyName("description")] string Description,
    [property: JsonPropertyName("papers_involved")] List<string> PapersInvolved,
    [property: JsonPropertyName("channel")] string? Channel,
    [property: JsonPropertyName("cytokine")] string? Cytokine,
    [property: JsonPropertyName("condition")] string? Condition,
    [property: JsonPropertyName("severity")] string? Severity,
    [property: JsonPropertyName("details")] string? Details);

public record ContradictionsResponse(
    [property: JsonPropertyName("contradictions")] List<ContradictionItem> Contradictions,
    [property: JsonPropertyName("count")] int Count);

public record LiteratureReviewSectionResponse(
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("content")] string Content,
    [property: JsonPropertyName("citations")] List<string> Citations,
    [property: JsonPropertyName("word_count")] int WordCount);

public record LiteratureReviewResponse(
    [property: JsonPropertyName("topic")] string Topic,
    [property: JsonPropertyName("sections")] List<LiteratureReviewSectionResponse> Sections,
    [property: JsonPropertyName("total_words")] int TotalWords);

public record ReviewExportRequestBody
{
    [property: JsonPropertyName("title")] public required string Title { get; init; }
    [property: JsonPropertyName("authors")] public required List<string> Authors { get; init; }
    [property: JsonPropertyName("abstract")] public string Abstract { get; init; } = "";
    [property: JsonPropertyName("sections")] public required List<Dictionary<string, object>> Sections { get; init; }
}

public record ExportMarkdownResponse(
    [property: JsonPropertyName("markdown")] string Markdown);

// Paper detail models for browse/view
public record PaperDetail(
    [property: JsonPropertyName("id")] string Id,
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("authors")] List<string> Authors,
    [property: JsonPropertyName("abstract")] string Abstract,
    [property: JsonPropertyName("journal")] string? Journal,
    [property: JsonPropertyName("year")] int? Year,
    [property: JsonPropertyName("pmid")] string? Pmid,
    [property: JsonPropertyName("doi")] string? Doi,
    [property: JsonPropertyName("url")] string? Url,
    [property: JsonPropertyName("causal_chains")] List<Dictionary<string, object>> CausalChains);

public record PaperListItem(
    [property: JsonPropertyName("id")] string Id,
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("channel")] string? Channel,
    [property: JsonPropertyName("cytokine")] string? Cytokine,
    [property: JsonPropertyName("year")] int? Year);
