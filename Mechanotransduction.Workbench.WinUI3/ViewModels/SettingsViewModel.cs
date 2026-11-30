using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Mechanotransduction_Workbench_WinUI3.Services;
using Microsoft.UI.Xaml.Media;

namespace Mechanotransduction_Workbench_WinUI3.ViewModels;

/// <summary>
/// ViewModel for the Settings page, including AI model configuration.
/// </summary>
public partial class SettingsViewModel : ObservableObject
{
    private readonly ApiService _api;

    // Cached brushes from Application.Resources (defined in App.xaml).
    // Reusing shared SolidColorBrush resources instead of creating new instances
    // on every status update prevents XAML "Cannot resolve TargetProperty Color"
    // COMExceptions that occur when new brush objects are bound to Foreground.
    private static readonly Lazy<SolidColorBrush> StatusIdleBrush =
        new(() => GetResourceBrush("StatusIdleBrush", new SolidColorBrush(Microsoft.UI.Colors.Gray)));
    private static readonly Lazy<SolidColorBrush> StatusRunningBrush =
        new(() => GetResourceBrush("StatusRunningBrush", new SolidColorBrush(Microsoft.UI.Colors.LightGray)));
    private static readonly Lazy<SolidColorBrush> StatusDoneBrush =
        new(() => GetResourceBrush("StatusDoneBrush", new SolidColorBrush(Microsoft.UI.Colors.LightGreen)));
    private static readonly Lazy<SolidColorBrush> StatusErrorBrush =
        new(() => GetResourceBrush("StatusErrorBrush", new SolidColorBrush(Microsoft.UI.Colors.OrangeRed)));

    private static SolidColorBrush GetResourceBrush(string key, Microsoft.UI.Xaml.Media.SolidColorBrush fallback)
    {
        try
        {
            var app = Microsoft.UI.Xaml.Application.Current;
            if (app != null && app.Resources.TryGetValue(key, out var value) && value is SolidColorBrush brush)
            {
                return brush;
            }
        }
        catch { }
        return fallback;
    }

    [ObservableProperty]
    private string _llmBaseUrl = "http://127.0.0.1:50191/v1";

    [ObservableProperty]
    private string _llmModel = "qwen2.5-1.5b-instruct-qnn-npu";

    [ObservableProperty]
    private string _llmTemperature = "0.1";

    [ObservableProperty]
    private string _llmMaxTokens = "4096";

    [ObservableProperty]
    private string _llmTimeout = "120.0";

    [ObservableProperty]
    private string _statusMessage = "Ready";

    [ObservableProperty]
    private SolidColorBrush _statusForeground = StatusIdleBrush.Value;

    public SettingsViewModel(ApiService api)
    {
        _api = api;
        _ = LoadModelConfigAsync();
    }

    [RelayCommand]
    public async Task LoadModelConfigAsync()
    {
        try
        {
            System.Diagnostics.Debug.WriteLine("[SETTINGS] LoadModelConfigAsync: starting");
            await SafeUiThread(() =>
            {
                StatusMessage = "Loading model configuration...";
                StatusForeground = StatusIdleBrush.Value;
            });

            var config = await _api.GetAsync<ModelConfigDto>("/api/model/config");
            System.Diagnostics.Debug.WriteLine($"[SETTINGS] LoadModelConfigAsync: config received: {config}");

            await SafeUiThread(() =>
            {
                LlmBaseUrl = config.BaseUrl ?? LlmBaseUrl;
                LlmModel = config.Model ?? LlmModel;
                LlmTemperature = config.Temperature.ToString(CultureInfo.InvariantCulture);
                LlmMaxTokens = config.MaxTokens.ToString(CultureInfo.InvariantCulture);
                LlmTimeout = config.Timeout.ToString(CultureInfo.InvariantCulture);
                StatusMessage = "Model configuration loaded.";
                StatusForeground = StatusDoneBrush.Value;
            });
            System.Diagnostics.Debug.WriteLine("[SETTINGS] LoadModelConfigAsync: completed");
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[SETTINGS] LoadModelConfigAsync: exception: {ex.Message}");
            try
            {
                await SafeUiThread(() =>
                {
                    StatusMessage = $"Failed to load config: {ex.Message}";
                    StatusForeground = StatusErrorBrush.Value;
                });
            }
            catch
            {
                System.Diagnostics.Debug.WriteLine($"LoadModelConfigAsync: unable to report error: {ex.Message}");
            }
        }
    }

    [RelayCommand]
    public async Task TestConnectionAsync()
    {
        try
        {
            await SafeUiThread(() =>
            {
                StatusMessage = "Testing AI endpoint connection...";
                StatusForeground = StatusRunningBrush.Value;
            });

            var config = new ModelConfigUpdateDto
            {
                BaseUrl = LlmBaseUrl ?? "",
                Model = LlmModel ?? "",
                Temperature = ParseDouble(LlmTemperature, 0.1),
                MaxTokens = ParseInt(LlmMaxTokens, 4096),
                Timeout = ParseDouble(LlmTimeout, 120.0),
            };

            var result = await _api.PostAsync<ModelConfigUpdateDto, ModelConfigDto>(
                "/api/model/config/test", config);

            await SafeUiThread(() =>
            {
                StatusMessage = "AI endpoint connection successful.";
                StatusForeground = StatusDoneBrush.Value;
            });
        }
        catch (Exception ex)
        {
            try
            {
                await SafeUiThread(() =>
                {
                    StatusMessage = $"AI endpoint test failed: {ex.Message}";
                    StatusForeground = StatusErrorBrush.Value;
                });
            }
            catch
            {
                System.Diagnostics.Debug.WriteLine($"TestConnectionAsync: unable to report error: {ex.Message}");
            }
        }
    }

    [RelayCommand]
    public async Task SaveModelConfigAsync()
    {
        try
        {
            System.Diagnostics.Debug.WriteLine("[SETTINGS] SaveModelConfigAsync: starting");
            await SafeUiThread(() =>
            {
                StatusMessage = "Saving model configuration...";
                StatusForeground = StatusRunningBrush.Value;
            });

            var request = new ModelConfigUpdateDto
            {
                BaseUrl = LlmBaseUrl ?? "",
                Model = LlmModel ?? "",
                Temperature = ParseDouble(LlmTemperature, 0.1),
                MaxTokens = ParseInt(LlmMaxTokens, 4096),
                Timeout = ParseDouble(LlmTimeout, 120.0),
            };
            System.Diagnostics.Debug.WriteLine($"[SETTINGS] SaveModelConfigAsync: request={request}");

            ModelConfigDto? result = null;
            try
            {
                result = await _api.PostAsync<ModelConfigUpdateDto, ModelConfigDto>(
                    "/api/model/config", request);
                System.Diagnostics.Debug.WriteLine($"[SETTINGS] SaveModelConfigAsync: result={result}");
            }
            catch (Exception ex)
            {
                System.Diagnostics.Debug.WriteLine($"[SETTINGS] SaveModelConfigAsync: PostAsync exception: {ex.Message}");
                await SafeUiThread(() =>
                {
                    StatusMessage = $"Failed to save config: {ex.Message}";
                    StatusForeground = StatusErrorBrush.Value;
                });
                return;
            }

            if (result == null)
            {
                System.Diagnostics.Debug.WriteLine("[SETTINGS] SaveModelConfigAsync: result is null");
                await SafeUiThread(() =>
                {
                    StatusMessage = "Failed to save config: backend returned empty response.";
                    StatusForeground = StatusErrorBrush.Value;
                });
                return;
            }

            await SafeUiThread(() =>
            {
                try
                {
                    LlmBaseUrl = result.BaseUrl ?? LlmBaseUrl;
                    LlmModel = result.Model ?? LlmModel;
                    LlmTemperature = result.Temperature.ToString(CultureInfo.InvariantCulture);
                    LlmMaxTokens = result.MaxTokens.ToString(CultureInfo.InvariantCulture);
                    LlmTimeout = result.Timeout.ToString(CultureInfo.InvariantCulture);
                    StatusMessage = "Model configuration saved.";
                    StatusForeground = StatusDoneBrush.Value;
                }
                catch (Exception ex)
                {
                    StatusMessage = $"Failed to apply saved config: {ex.Message}";
                    StatusForeground = StatusErrorBrush.Value;
                }
            });
            System.Diagnostics.Debug.WriteLine("[SETTINGS] SaveModelConfigAsync: completed");
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[SETTINGS] SaveModelConfigAsync: outer exception: {ex.Message}");
            try
            {
                await SafeUiThread(() =>
                {
                    StatusMessage = $"Failed to save config: {ex.Message}";
                    StatusForeground = StatusErrorBrush.Value;
                });
            }
            catch
            {
                // If we cannot even marshal to the UI thread, record and swallow
                // to avoid an unhandled exception crashing the process.
                System.Diagnostics.Debug.WriteLine($"SaveModelConfigAsync: unable to report error: {ex.Message}");
            }
        }
    }

    /// <summary>
    /// Safely parses a string to double, returning the fallback value on failure.
    /// Prevents XAML binding conversion exceptions from invalid numeric input.
    /// </summary>
    private static double ParseDouble(string? value, double fallback)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return fallback;
        }
        return double.TryParse(value, NumberStyles.Any, CultureInfo.InvariantCulture, out var result)
            ? result
            : fallback;
    }

    /// <summary>
    /// Safely parses a string to int, returning the fallback value on failure.
    /// Prevents XAML binding conversion exceptions from invalid numeric input.
    /// </summary>
    private static int ParseInt(string? value, int fallback)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return fallback;
        }
        return int.TryParse(value, NumberStyles.Any, CultureInfo.InvariantCulture, out var result)
            ? result
            : fallback;
    }

    /// <summary>
    /// Marshals an action to the UI thread without ever throwing.
    /// If we are on the UI thread (confirmed via DispatcherQueue.HasThreadAccess),
    /// the action runs inline. Otherwise it is marshaled via DispatcherQueue.
    /// If the DispatcherQueue is unavailable or TryEnqueue fails, the action is
    /// attempted inline as a last resort (guarded by try/catch) so that UI
    /// updates are never silently dropped.
    /// </summary>
    private static async Task SafeUiThread(Action action)
    {
        try
        {
            var dispatcher = App.DispatcherQueue;

            // Confirmed on the UI thread: run inline.
            if (dispatcher != null && dispatcher.HasThreadAccess)
            {
                try { action(); }
                catch (Exception ex) { System.Diagnostics.Debug.WriteLine($"SafeUiThread: inline action threw: {ex.Message}"); }
                return;
            }

            // Dispatcher available but not on UI thread: marshal via TryEnqueue.
            if (dispatcher != null)
            {
                var tcs = new TaskCompletionSource<bool>();
                bool enqueued = dispatcher.TryEnqueue(() =>
                {
                    try { action(); tcs.SetResult(true); }
                    catch (Exception ex)
                    {
                        System.Diagnostics.Debug.WriteLine($"SafeUiThread: marshaled action threw: {ex.Message}");
                        tcs.SetException(ex);
                    }
                });
                if (enqueued)
                {
                    await tcs.Task;
                    return;
                }
                System.Diagnostics.Debug.WriteLine("SafeUiThread: TryEnqueue returned false; attempting inline fallback.");
            }
            else
            {
                System.Diagnostics.Debug.WriteLine("SafeUiThread: DispatcherQueue is null; attempting inline fallback.");
            }

            // Last resort: try inline. Cross-thread access will throw but is caught below.
            try { action(); }
            catch (Exception ex) { System.Diagnostics.Debug.WriteLine($"SafeUiThread: inline fallback action threw: {ex.Message}"); }
        }
        catch (Exception ex)
        {
            // Never throw from SafeUiThread — callers may be in catch blocks.
            System.Diagnostics.Debug.WriteLine($"SafeUiThread failed: {ex.Message}");
        }
    }
}

// Data transfer objects matching the FastAPI /api/model/config contract
public record ModelConfigDto(
    [property: JsonPropertyName("base_url")] string? BaseUrl,
    [property: JsonPropertyName("model")] string? Model,
    [property: JsonPropertyName("temperature")] double Temperature,
    [property: JsonPropertyName("max_tokens")] int MaxTokens,
    [property: JsonPropertyName("timeout")] double Timeout);

public record ModelConfigUpdateDto
{
    [property: JsonPropertyName("base_url")]
    public string BaseUrl { get; set; } = "";

    [property: JsonPropertyName("model")]
    public string Model { get; set; } = "";

    [property: JsonPropertyName("temperature")]
    public double Temperature { get; set; } = 0.1;

    [property: JsonPropertyName("max_tokens")]
    public int MaxTokens { get; set; } = 4096;

    [property: JsonPropertyName("timeout")]
    public double Timeout { get; set; } = 120.0;
}