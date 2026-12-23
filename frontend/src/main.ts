import { startApp } from './app';
import { hideBrowserMenu } from './ui/browser-menu';
import { startPlatform } from './ui/platform';
import { bootScale } from './ui/ui-scale';

hideBrowserMenu();
startPlatform();
bootScale();
void startApp();
