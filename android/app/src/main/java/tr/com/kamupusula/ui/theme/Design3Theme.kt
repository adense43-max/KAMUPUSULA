package tr.com.kamupusula.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val Design3LightScheme = lightColorScheme(
    primary = Design3Palette.HeroGradientStart,
    onPrimary = Color.White,
    secondary = Design3Palette.MatchEmerald,
    onSecondary = Color.White,
    background = Design3Palette.BackgroundLight,
    onBackground = Design3Palette.TextPrimaryLight,
    surface = Design3Palette.CardSurfaceLight,
    onSurface = Design3Palette.TextPrimaryLight,
    onSurfaceVariant = Design3Palette.TextSecondaryLight,
    outline = Design3Palette.CardBorderLight,
    error = Design3Palette.ErrorRed,
    onError = Color.White
)

private val Design3DarkScheme = darkColorScheme(
    primary = Color(0xFF818CF8),
    onPrimary = Color(0xFF1E1B4B),
    secondary = Color(0xFF34D399),
    onSecondary = Color(0xFF064E3B),
    background = Design3Palette.BackgroundDark,
    onBackground = Design3Palette.TextPrimaryDark,
    surface = Design3Palette.CardSurfaceDark,
    onSurface = Design3Palette.TextPrimaryDark,
    onSurfaceVariant = Design3Palette.TextSecondaryDark,
    outline = Design3Palette.CardBorderDark,
    error = Color(0xFFF87171),
    onError = Color(0xFF450A0A)
)

val Design3Typography = Typography(
    titleLarge = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.Bold, fontSize = 20.sp, lineHeight = 26.sp),
    titleMedium = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.SemiBold, fontSize = 16.sp, lineHeight = 22.sp),
    bodyMedium = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 20.sp),
    labelMedium = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp, fontFeatureSettings = "tnum")
)

val Design3Shapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(14.dp),
    large = RoundedCornerShape(18.dp),
    extraLarge = RoundedCornerShape(24.dp)
)

private val DefaultExtended = Design3ExtendedColors(
    cardBorder = Design3Palette.CardBorderLight,
    matchBadge = Design3Palette.MatchEmerald,
    matchBadgeContainer = Design3Palette.MatchEmeraldContainer,
    deadlineBadge = Design3Palette.DeadlineAmber,
    deadlineBadgeContainer = Design3Palette.DeadlineAmberContainer,
    adSurface = Color(0xFFEEF2F7),
    isHighContrast = false
)

val LocalDesign3Colors = staticCompositionLocalOf { DefaultExtended }

object KamuPusulaDesign3 {
    val extended: Design3ExtendedColors
        @Composable @ReadOnlyComposable get() = LocalDesign3Colors.current
    val borderWidth: Dp
        @Composable @ReadOnlyComposable get() = if (extended.isHighContrast) 1.5.dp else 1.dp
}

@Composable
fun KamuPusulaDesign3Theme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    highContrast: Boolean = false,
    content: @Composable () -> Unit
) {
    val baseScheme = if (darkTheme) Design3DarkScheme else Design3LightScheme
    val colorScheme = if (!highContrast) baseScheme else if (darkTheme) {
        baseScheme.copy(background = Color.Black, surface = Color(0xFF0F172A), onSurface = Color.White, outline = Color(0xFF94A3B8))
    } else {
        baseScheme.copy(background = Color.White, surface = Color.White, onSurface = Color.Black, outline = Color(0xFF475569))
    }
    val extended = DefaultExtended.copy(
        cardBorder = colorScheme.outline,
        adSurface = if (darkTheme) Color(0xFF1E293B) else Color(0xFFEEF2F7),
        isHighContrast = highContrast
    )
    CompositionLocalProvider(LocalDesign3Colors provides extended) {
        MaterialTheme(colorScheme = colorScheme, typography = Design3Typography, shapes = Design3Shapes, content = content)
    }
}
