package tr.com.kamupusula.ui.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

object Design3Palette {
    val HeroGradientStart = Color(0xFF4338CA)
    val HeroGradientEnd = Color(0xFF2563EB)
    val BackgroundLight = Color(0xFFF4F7FB)
    val CardSurfaceLight = Color(0xFFFFFFFF)
    val CardBorderLight = Color(0xFFE6ECF5)
    val BackgroundDark = Color(0xFF0B1120)
    val CardSurfaceDark = Color(0xFF162033)
    val CardBorderDark = Color(0xFF24324B)
    val MatchEmerald = Color(0xFF059669)
    val MatchEmeraldContainer = Color(0xFFD1FAE5)
    val DeadlineAmber = Color(0xFFD97706)
    val DeadlineAmberContainer = Color(0xFFFEF3C7)
    val ErrorRed = Color(0xFFDC2626)
    val TextPrimaryLight = Color(0xFF0F172A)
    val TextSecondaryLight = Color(0xFF475569)
    val TextPrimaryDark = Color(0xFFF8FAFC)
    val TextSecondaryDark = Color(0xFF94A3B8)
}

@Immutable
data class Design3ExtendedColors(
    val cardBorder: Color,
    val matchBadge: Color,
    val matchBadgeContainer: Color,
    val deadlineBadge: Color,
    val deadlineBadgeContainer: Color,
    val adSurface: Color,
    val isHighContrast: Boolean
)
