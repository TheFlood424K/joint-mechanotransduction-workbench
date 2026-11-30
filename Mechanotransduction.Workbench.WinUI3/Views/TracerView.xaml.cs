using Microsoft.UI.Xaml.Controls;

namespace Mechanotransduction_Workbench_WinUI3.Views;

public sealed partial class TracerView : UserControl
{
    public ViewModels.TracerViewModel ViewModel { get; }

    public TracerView(ViewModels.TracerViewModel viewModel)
    {
            ViewModel = viewModel;
        this.InitializeComponent();
    }
}
