using Microsoft.UI.Xaml.Controls;
using Mechanotransduction_Workbench_WinUI3.ViewModels;

namespace Mechanotransduction_Workbench_WinUI3.Views;

public sealed partial class SettingsView : UserControl
{
    public ViewModels.SettingsViewModel ViewModel { get; }

    public SettingsView(ViewModels.SettingsViewModel viewModel)
    {
            ViewModel = viewModel;
        this.InitializeComponent();
    }
}
