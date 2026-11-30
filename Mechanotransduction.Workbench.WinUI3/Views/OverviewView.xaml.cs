using Microsoft.UI.Xaml.Controls;

namespace Mechanotransduction_Workbench_WinUI3.Views;

public sealed partial class OverviewView : UserControl
{
    public ViewModels.OverviewViewModel ViewModel { get; }

    public OverviewView(ViewModels.OverviewViewModel viewModel)
    {
            ViewModel = viewModel;
        this.InitializeComponent();
    }
}
