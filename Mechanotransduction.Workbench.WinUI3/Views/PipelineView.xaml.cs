using Microsoft.UI.Xaml.Controls;

namespace Mechanotransduction_Workbench_WinUI3.Views;

public sealed partial class PipelineView : UserControl
{
    public ViewModels.PipelineViewModel ViewModel { get; }

    public PipelineView(ViewModels.PipelineViewModel viewModel)
    {
            ViewModel = viewModel;
        this.InitializeComponent();
    }
}
