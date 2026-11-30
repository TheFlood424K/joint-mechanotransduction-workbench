using Microsoft.UI.Xaml.Controls;

namespace Mechanotransduction_Workbench_WinUI3.Views;

public sealed partial class SynthesisView : UserControl
{
    public ViewModels.SynthesisViewModel ViewModel { get; }

    public SynthesisView(ViewModels.SynthesisViewModel viewModel)
    {
            ViewModel = viewModel;
        this.InitializeComponent();
    }
}
