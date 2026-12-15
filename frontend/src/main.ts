import { startApp } from './app';
import { startPlatform } from './ui/platform';
import { bootScale } from './ui/ui-scale';

startPlatform();
bootScale();
void startApp();
