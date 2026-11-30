using System.Collections.Generic;
using System.Text.Json.Serialization;
using Mechanotransduction_Workbench_WinUI3.ViewModels;

namespace Mechanotransduction_Workbench_WinUI3.Services;

[JsonSerializable(typeof(PaperStatsSummary))]
[JsonSerializable(typeof(PathwayTrace))]
[JsonSerializable(typeof(StimulusInfo))]
[JsonSerializable(typeof(TransducerInfo))]
[JsonSerializable(typeof(PipelineResponse))]
[JsonSerializable(typeof(PipelineStats))]
[JsonSerializable(typeof(CollectionResponse))]
[JsonSerializable(typeof(PaperSearchResponse))]
[JsonSerializable(typeof(ComparisonTableResponse))]
[JsonSerializable(typeof(ContradictionItem))]
[JsonSerializable(typeof(ContradictionsResponse))]
[JsonSerializable(typeof(LiteratureReviewSectionResponse))]
[JsonSerializable(typeof(LiteratureReviewResponse))]
[JsonSerializable(typeof(ReviewExportRequestBody))]
[JsonSerializable(typeof(ExportMarkdownResponse))]
[JsonSerializable(typeof(PaperDetail))]
[JsonSerializable(typeof(PaperListItem))]
[JsonSerializable(typeof(List<string>))]
[JsonSerializable(typeof(List<Dictionary<string, object>>))]
[JsonSerializable(typeof(Dictionary<string, int>))]
[JsonSerializable(typeof(Dictionary<string, object>))]
[JsonSerializable(typeof(ModelConfigDto))]
[JsonSerializable(typeof(ModelConfigUpdateDto))]
internal partial class WorkbenchJsonContext : JsonSerializerContext
{
}
